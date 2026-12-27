\newpage

# Chapter 49: Screen-Space Reflections

The environment map shows the sky, but not the objects in the scene. In this chapter, smooth surfaces reflect what stands next to them. For each pixel, a ray follows the mirror direction through the depth buffer until it hits something.

---

## Introduction

In **Chapter 38**, the prefiltered environment map gave our materials reflections. Look at the gold sphere in the Sandbox: it reflects the sky and a dark horizon. But it stands on bright marble, and there is no marble in the reflection. The environment map was made from one HDRI photo, and it knows nothing about our scene.

We cannot ask the scene what lies in the mirror direction. The GPU has only triangles, and no way to search them quickly. But we have a picture of the scene, with the depth of every pixel, and in **Chapter 48** the depth buffer already answered whether a point is hidden.

**This chapter's solution**: walk along the reflected ray in small steps. At each step, compare the depth of the ray with the depth buffer. As soon as the ray is behind the surface that the camera sees there, it has hit something, and the color of that pixel is the reflection. This is **SSR**, screen-space reflections.

Like SSAO, it knows only what is on the screen. Where the ray finds nothing, the environment map still gives the answer.

---

## What We're Building

| Class / File | Description |
|---|---|
| **ssr.shader** | Follows one ray per pixel through the depth buffer. |
| **SSREffect** | Runs the shader, blurs the result for rough surfaces, and keeps the last frame. |
| **pbr_lighting.glsl** update | Uses the result in place of the environment map, where there is one. |
| **ForwardRenderPath**, **DeferredRenderPath** update | Run the effect next to SSAO. |
| **SceneRenderer** update | Owns the effect and gives it the finished color of each frame. |
| **SandboxApp** update | An "SSR" panel and a polished floor. |

---

## Background

### Which picture does the ray read?

The ray ends at a pixel, and we need the lit color of that pixel. There are two ways to get it.

**After the lighting.** The color of this frame is finished, so read it, and add the reflection on top. But the lighting has already added the reflection of the environment map to every pixel. A hit would then count twice. To take the first one out again, the lighting would have to write it into a texture of its own.

**Before the lighting.** The shader finds the reflection first, and the lighting then decides per pixel between the screen and the environment map. Nothing counts twice. But the color of this frame does not exist yet, so the ray reads the color of the **last** frame.

We take the second way. It has the same place in the frame as SSAO, and it works in all three paths: a mirror ray needs only depth and normals, and the lighting shader knows how rough and how metallic the surface is.

```mermaid
flowchart LR
    depth["Depth, normals"] --> ssao["SSAO"]
    depth --> ssr["SSR"]
    ssao --> lighting["Lighting"]
    ssr --> lighting
    lighting --> sky["Skybox"] --> glass["Glass, outlines, post-processing"]
    sky --> store["Stored color"]
    store -. "next frame" .-> ssr
```

There is a bonus. The last frame already contains reflections. A mirror that shows a mirror gets one more bounce with every frame.

### Where was this point in the last frame?

If the camera moves, the point that the ray hits was at another place on the screen one frame ago. We know its position now, in view space. The inverse view matrix takes it into the world, and the view-projection matrix of the last frame takes it to its old place on the screen:

$$p_{last} = P_{last}\,V_{last}\,V^{-1}\,p$$

This is called **reprojection**. It is exact for everything that the last frame showed. A surface that was hidden then and is visible now gets the color of whatever covered it, for one frame. An object that moves by itself is reflected one frame late, which is hard to see.

### Steps of equal length

The obvious way to follow a ray is to go a fixed distance in the world with each step. On the screen, these steps are not equal at all. For a ray of 15 units that starts on the floor three units in front of the camera, 64 steps and a screen 1080 pixels high, the first step jumps over 63 pixels and the last one over 2. Near the camera we would miss objects, and far away we would test the same pixel again and again.

There is a better way, because a perspective projection keeps straight lines straight. That is true for `x` and `y`, and after the division by `w` it is true for the depth value as well. So we project only the two ends of the ray, and everything between them is a plain `mix()`:

```
 depth
   ^
   | ─────────────┐           b     a, b: projected ends of the ray
   |              │        o        o:    steps, all the same length
   |              │     x           ─:    depth buffer, with an object at the right
   |           o  └────────────     x:    first step behind the surface
   |        o
   |     o
   |  a
   +----------------------------> position on the screen
```

The same ray now moves 12 pixels with each step.

### From a step to a hit

At the step marked `x`, the ray is behind the surface for the first time. The hit lies between this step and the one before it. We halve this interval six times and keep the half where the change happens. That finds the place 64 times more exactly than the step alone.

But being behind a surface does not mean touching it. A ray that passes far behind the gold sphere is hidden by the sphere as well. So we compare the distance between the ray and the surface at the refined point. If it is larger than an assumed **thickness**, the ray passed behind the object, and we go on.

The thickness is a guess, because the depth buffer does not know where an object ends. This is the same limit as in Chapter 48.

### Rough surfaces

One ray gives a perfect mirror image. A rough surface shows a blurred one, because its microfacets point in many directions. Chapter 38 solved this for the environment map with blurred copies in the mipmaps: the rougher the surface, the smaller the mipmap. We do the same here and generate mipmaps of the finished reflection.

Beyond a certain roughness, one ray says too little, and we fade to the environment map.

---

## Step 1: The Ray Shader

The shader starts from the position of its pixel, so it includes `view_position.glsl` from Chapter 48. First, correct the comment there.

**Update `VizEngine/src/resources/shaders/view_position.glsl`:**

```diff
 // Chapter 48: view-space position and normal of a pixel, for screen-space effects.
-// Included by ssao.shader and ssao_blur.shader. The includer brings the #version line.
+// Included by ssao.shader, ssao_blur.shader and ssr.shader (Chapter 49). The includer brings the #version line.
 
 layout(binding = 1) uniform sampler2D u_NormalTexture;   // World space, w = 0 for the background
 layout(binding = 12) uniform sampler2D u_DepthTexture;
```

**Create `VizEngine/src/resources/shaders/ssr.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 49: what a mirror at each pixel would show, as far as it is on the screen
layout(location = 0) in vec3 aPos;

void main()
{
    gl_Position = vec4(aPos, 1.0);
}


#shader fragment
#version 460 core

// rgb = reflected color * a, a = how far to trust it (0 = nothing found).
// Multiplied, so that a blur over found and missing pixels has the right color
out vec4 Reflection;

#include "view_position.glsl"

layout(binding = 0) uniform sampler2D u_LastColor;  // The lit scene, one frame ago

uniform mat4 u_Projection;
uniform mat4 u_ViewToLastClip;  // From view space now to clip space in the last frame
uniform int u_StepCount;
uniform float u_MaxDistance;    // World units
uniform float u_Thickness;      // World units

const int REFINE_STEPS = 6;
const float EDGE_FADE = 0.1;    // Part of the screen

// 16 different offsets for a 4x4 block, as in ssao.shader
const int OFFSET[16] = int[](
     0,  8,  2, 10,
    12,  4, 14,  6,
     3, 11,  1,  9,
    15,  7, 13,  5
);

// "Screen" means xy = texture coordinates, z = the value in the depth buffer
vec3 ViewToScreen(vec3 position)
{
    vec4 clip = u_Projection * vec4(position, 1.0);
    return clip.xyz / clip.w * 0.5 + 0.5;
}

vec3 ScreenToView(vec3 screen)
{
    vec4 position = u_InvProjection * vec4(screen * 2.0 - 1.0, 1.0);
    return position.xyz / position.w;
}

// Unfiltered: between a near object and the background, a filtered depth would be a surface that does not exist
float DepthAt(vec2 uv)
{
    ivec2 size = textureSize(u_DepthTexture, 0);
    return texelFetch(u_DepthTexture, clamp(ivec2(uv * vec2(size)), ivec2(0), size - 1), 0).r;
}

bool IsBehind(vec3 screen)
{
    float depth = DepthAt(screen.xy);
    return depth < 1.0 && screen.z > depth;  // 1 = background, nothing is behind it
}
```

We work in two spaces. View space has real distances, so the direction and the thickness belong there. Screen space has the straight line and the depth buffer. `ViewToScreen()` and `ScreenToView()` change between them.

`DepthAt()` reads one exact pixel, while SSAO reads a filtered depth. Filtering is right on a flat surface, but wrong at the edge of an object: the average of a near and a far depth is a wall between them that does not exist. SSAO averages many samples, so a few wrong ones matter little. Our search for the hit would find this wall every time, because the ray must cross it.

The search itself comes next.

**Continue `VizEngine/src/resources/shaders/ssr.shader`:**

```glsl
// Follow the ray from a to b, both in screen space. Returns true and the point where it goes into a surface
bool Trace(vec3 a, vec3 b, float jitter, out vec3 hit)
{
    float previous = 0.0;
    bool wasBehind = false;

    for (int i = 1; i <= u_StepCount; ++i)
    {
        float t = (float(i) - jitter) / float(u_StepCount);
        bool behind = IsBehind(mix(a, b, t));

        if (behind && !wasBehind)
        {
            // It went behind something since the last step. Halve the interval to find where
            float front = previous;
            float back = t;
            for (int k = 0; k < REFINE_STEPS; ++k)
            {
                float middle = 0.5 * (front + back);
                if (IsBehind(mix(a, b, middle)))
                    back = middle;
                else
                    front = middle;
            }
            hit = mix(a, b, back);

            // Far behind the surface: the ray passes behind an object and does not touch it
            float surfaceZ = ScreenToView(vec3(hit.xy, DepthAt(hit.xy))).z;
            if (surfaceZ - ScreenToView(hit).z < u_Thickness)
                return true;
        }

        previous = t;
        wasBehind = behind;
    }
    return false;
}
```

- **`behind && !wasBehind`** looks for the moment when the ray goes behind something. While it stays behind the same object, there is nothing new to test.
- **The order matters.** First halve the interval, then test the thickness. At the step itself, the ray can already be far behind a surface that it did hit. Testing there would leave holes.
- **`jitter`** moves the steps of each pixel by a different part of a step. Without it, all pixels miss the same thin object at the same place, and you see steps at the edges. The 4x4 pattern is the one from `ssao.shader`.

**Continue `VizEngine/src/resources/shaders/ssr.shader`:**

```glsl
void main()
{
    Reflection = vec4(0.0);

    ivec2 pixel = ivec2(gl_FragCoord.xy);
    vec4 normal = texelFetch(u_NormalTexture, pixel, 0);
    if (normal.w < 0.5)
        return;  // Background

    vec2 size = vec2(textureSize(u_DepthTexture, 0));
    vec3 P = ViewPosition(gl_FragCoord.xy / size);
    vec3 N = normalize(mat3(u_View) * normal.xyz);
    vec3 R = reflect(normalize(P), N);

    // All of a pixel has one depth, so the ray would hit the surface it starts from.
    // Start higher by the size of two pixels, which grows with the distance
    float pixelSize = -P.z * 2.0 / (u_Projection[1][1] * size.y);
    vec3 start = P + N * 2.0 * pixelSize;

    // A ray towards the camera must end before the near plane, where the projection flips
    float rayLength = u_MaxDistance;
    float nearZ = ScreenToView(vec3(0.5, 0.5, 0.0)).z;
    if (R.z > 0.0)
        rayLength = min(rayLength, 0.99 * (nearZ - start.z) / R.z);
    if (rayLength <= 0.0)
        return;

    // A straight line stays straight in the projection, its depth included.
    // So two points are enough, and all steps between them have the same length on the screen
    vec3 a = ViewToScreen(start);
    vec3 b = ViewToScreen(start + R * rayLength);

    // Cut it at the edge of the screen, so that no step is wasted outside
    vec2 delta = b.xy - a.xy;
    vec2 room = mix(a.xy, 1.0 - a.xy, greaterThan(delta, vec2(0.0))) / max(abs(delta), vec2(1e-6));
    b = mix(a, b, clamp(min(room.x, room.y), 0.0, 1.0));

    float jitter = float(OFFSET[(pixel.y % 4) * 4 + pixel.x % 4]) / 16.0;
    vec3 hit;
    if (!Trace(a, b, jitter, hit))
        return;

    // Where was this point in the last frame?
    vec3 hitView = ScreenToView(hit);
    vec4 lastClip = u_ViewToLastClip * vec4(hitView, 1.0);
    if (lastClip.w <= 0.0)
        return;
    vec2 lastUV = lastClip.xy / lastClip.w * 0.5 + 0.5;

    // Fade out before the edge of the screen and before the end of the ray
    vec2 fade = smoothstep(vec2(0.0), vec2(EDGE_FADE), min(lastUV, 1.0 - lastUV));
    float confidence = fade.x * fade.y
        * (1.0 - smoothstep(0.8, 1.0, distance(hitView, P) / u_MaxDistance));

    // Each frame reads the last one, so a single broken pixel would stay forever and spread
    vec3 color = texture(u_LastColor, lastUV).rgb;
    if (any(isnan(color)) || any(isinf(color)))
        return;

    Reflection = vec4(color, 1.0) * confidence;
}
```

- **The start point.** Without the offset, the ray would hit the floor it starts from. The offset must follow the size of a pixel. A fixed distance would work at one window size and fail at a smaller one, where each pixel covers more of the floor. `u_Projection[1][1]` is $1 / \tan(fov / 2)$, so `pixelSize` is the height of the view at this distance divided by the number of pixels.
- **The near plane.** A point behind the camera has a negative `w`, and the division would put it on the wrong side of the screen. A ray towards the camera therefore ends just before the near plane. Depth 0 is the near plane, so `ScreenToView()` can tell us where it is.
- **`room`** is how far the ray can go before it leaves the screen, as a part of its length, once for `x` and once for `y`.
- **`confidence`** goes to 0 at the edge of the screen. Otherwise the reflection of an object that is partly outside would end in a hard line.
- **The test for NaN and infinity** looks paranoid, but this effect reads its own output. In Chapter 40, a broken pixel would be gone in the next frame. Here it would be reflected, blurred into the mipmaps and stored again.

---

## Step 2: SSREffect

The class has the shape of `SSAOEffect`. New is `StoreFrame()`, which keeps the color for the next frame.

**Create `VizEngine/src/VizEngine/Renderer/SSREffect.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/SSREffect.h
// Chapter 49: Screen-space reflections from the depth, the normals and the color of the last frame.

#pragma once

#include "VizEngine/Core.h"
#include "glm.hpp"
#include <memory>

namespace VizEngine
{
	class Camera;
	class Framebuffer;
	class FullscreenQuad;
	class Renderer;
	class Shader;
	class Texture;

	/**
	 * Finds what each pixel would reflect if it were a mirror.
	 *
	 * The result replaces the reflection of the environment map in the lighting shaders, so it must
	 * be ready before the lighting starts. The color of this frame does not exist then, so the
	 * effect keeps a copy of the last one. That copy belongs to one camera: use one object per view.
	 */
	class VizEngine_API SSREffect
	{
	public:
		SSREffect(int width, int height);
		~SSREffect() = default;

		/**
		 * @param depth Finished depth of the opaque objects
		 * @param normals World-space normals, alpha 0 for the background
		 * @return Color times confidence, and the confidence in alpha. The mipmaps hold blurred versions.
		 *         Null without a last frame or on failure. Belongs to this object
		 */
		std::shared_ptr<Texture> Process(const Camera& camera, Renderer& renderer, FullscreenQuad& quad,
			const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals);

		/**
		 * Keep the lit scene for the next frame.
		 * @param color GL_RGB16F, with the size of this effect
		 */
		void StoreFrame(const Texture& color, const Camera& camera);

		/**
		 * Call this when a frame was not stored, or the next one would reflect an old picture.
		 */
		void ForgetFrame() { m_HasLastFrame = false; }

		void OnResize(int width, int height);

		// Settings
		void SetStepCount(int count) { m_StepCount = glm::clamp(count, 1, 256); }
		void SetMaxDistance(float distance) { m_MaxDistance = glm::max(distance, 0.1f); }
		void SetThickness(float thickness) { m_Thickness = glm::max(thickness, 0.001f); }

		int GetStepCount() const { return m_StepCount; }
		float GetMaxDistance() const { return m_MaxDistance; }
		float GetThickness() const { return m_Thickness; }

		/**
		 * The texture Process() returned last (for debug views).
		 */
		std::shared_ptr<Texture> GetTexture() const { return m_Texture; }

		bool IsValid() const { return m_IsValid; }

	private:
		bool CreateFramebuffer(int width, int height);

		std::shared_ptr<Shader> m_Shader;
		std::shared_ptr<Framebuffer> m_Framebuffer;
		std::shared_ptr<Texture> m_Texture;

		// The last frame
		std::shared_ptr<Texture> m_LastColor;
		glm::mat4 m_LastViewProjection = glm::mat4(1.0f);
		bool m_HasLastFrame = false;

		int m_StepCount = 64;
		float m_MaxDistance = 15.0f;  // World units
		float m_Thickness = 0.3f;     // World units

		bool m_IsValid = false;
	};
}
```

**Create `VizEngine/src/VizEngine/Renderer/SSREffect.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/SSREffect.cpp

#include "SSREffect.h"
#include "VizEngine/OpenGL/Commons.h"
#include "VizEngine/OpenGL/Framebuffer.h"
#include "VizEngine/OpenGL/FullscreenQuad.h"
#include "VizEngine/OpenGL/Renderer.h"
#include "VizEngine/OpenGL/Shader.h"
#include "VizEngine/OpenGL/Texture.h"
#include "VizEngine/Core/Camera.h"
#include "VizEngine/Log.h"

#include <glad/glad.h>
#include <exception>

namespace VizEngine
{
	SSREffect::SSREffect(int width, int height)
	{
		try
		{
			m_Shader = std::make_shared<Shader>("resources/shaders/ssr.shader");
		}
		catch (const std::exception& e)
		{
			VP_CORE_ERROR("SSREffect: Failed to load shader: {}", e.what());
			return;
		}

		m_IsValid = CreateFramebuffer(width, height);
		if (m_IsValid)
			VP_CORE_INFO("SSREffect created: {}x{}, {} steps", width, height, m_StepCount);
	}

	bool SSREffect::CreateFramebuffer(int width, int height)
	{
		// Process() fills the mipmaps, and the lighting reads a smaller one for a rougher surface
		m_Texture = std::make_shared<Texture>(width, height, GL_RGBA16F, GL_RGBA, GL_FLOAT);
		m_Texture->SetFilter(GL_LINEAR_MIPMAP_LINEAR, GL_LINEAR);

		m_Framebuffer = std::make_shared<Framebuffer>(width, height);
		m_Framebuffer->AttachColorTexture(m_Texture, 0);

		// Same format as the HDR color, StoreFrame() copies it bit by bit
		m_LastColor = std::make_shared<Texture>(width, height, GL_RGB16F, GL_RGB, GL_FLOAT);
		m_HasLastFrame = false;

		const bool complete = m_Framebuffer->IsComplete();
		m_Framebuffer->Unbind();

		if (!complete)
			VP_CORE_ERROR("SSREffect: Framebuffer not complete!");
		return complete;
	}

	void SSREffect::OnResize(int width, int height)
	{
		if (!m_Shader) return;
		m_IsValid = CreateFramebuffer(width, height);
	}

	std::shared_ptr<Texture> SSREffect::Process(const Camera& camera, Renderer& renderer, FullscreenQuad& quad,
		const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals)
	{
		if (!m_IsValid || !m_HasLastFrame || !depth || !normals) return nullptr;

		const glm::mat4 view = camera.GetViewMatrix();
		const glm::mat4 projection = camera.GetProjectionMatrix();

		renderer.DisableDepthTest();
		m_LastColor->Bind(TextureSlots::Albedo);
		normals->Bind(TextureSlots::Normal);
		depth->Bind(TextureSlots::Custom0);

		m_Framebuffer->Bind();
		m_Shader->Bind();
		m_Shader->SetMatrix4fv("u_View", view);
		m_Shader->SetMatrix4fv("u_Projection", projection);
		m_Shader->SetMatrix4fv("u_InvProjection", glm::inverse(projection));
		m_Shader->SetMatrix4fv("u_ViewToLastClip", m_LastViewProjection * glm::inverse(view));
		m_Shader->SetInt("u_StepCount", m_StepCount);
		m_Shader->SetFloat("u_MaxDistance", m_MaxDistance);
		m_Shader->SetFloat("u_Thickness", m_Thickness);
		quad.Render();
		m_Framebuffer->Unbind();

		glGenerateTextureMipmap(m_Texture->GetID());

		// Depth and normals are attachments of other passes
		for (int slot : { TextureSlots::Albedo, TextureSlots::Normal, TextureSlots::Custom0 })
		{
			glActiveTexture(GL_TEXTURE0 + slot);
			glBindTexture(GL_TEXTURE_2D, 0);
		}

		renderer.EnableDepthTest();
		return m_Texture;
	}

	void SSREffect::StoreFrame(const Texture& color, const Camera& camera)
	{
		if (!m_IsValid) return;

		glCopyImageSubData(color.GetID(), GL_TEXTURE_2D, 0, 0, 0, 0,
			m_LastColor->GetID(), GL_TEXTURE_2D, 0, 0, 0, 0,
			m_LastColor->GetWidth(), m_LastColor->GetHeight(), 1);
		m_LastViewProjection = camera.GetViewProjectionMatrix();
		m_HasLastFrame = true;
	}
}
```

`glGenerateTextureMipmap()` averages four pixels into one, again and again. This is why the shader multiplies the color with the confidence. A pixel without a hit is black with confidence 0. The average of a red hit and a miss is then half red with confidence 0.5, which means: take this half, and the other half from the environment map. Without the multiplication, the black would darken the color.

`glCopyImageSubData()` copies pixels between two textures without a shader and without a framebuffer. Both need the same format. We copy because the HDR texture itself is cleared at the start of the next frame.

`m_HasLastFrame` is false at the start and after a resize. `Process()` returns null then, and the frame uses only the environment map. After one frame, the reflections are there.

---

## Step 3: Use It in the Lighting

**Update `VizEngine/src/resources/shaders/pbr_lighting.glsl`:**

```diff
 layout(binding = 13) uniform sampler2D u_SSAOTexture;  // Same size as the screen
 uniform bool u_UseSSAO;
 
+// ============================================================================
+// Screen-Space Reflections (Chapter 49)
+// ============================================================================
+layout(binding = 14) uniform sampler2D u_SSRTexture;  // rgb = color * a, a = confidence, blurred in the mipmaps
+uniform bool u_UseSSR;
+
+// What the screen shows in the mirror direction. Alpha 0 where the environment map must answer
+vec4 SampleScreenReflection(float roughness)
+{
+    if (!u_UseSSR)
+        return vec4(0.0);
+
+    // A rough surface spreads the reflection over an angle that grows with roughness * roughness.
+    // An angle covers more pixels on a larger screen, so the height belongs to the blur
+    vec2 size = vec2(textureSize(u_SSRTexture, 0));
+    float lod = log2(1.0 + 0.1 * size.y * roughness * roughness);
+
+    // One ray per pixel says little about a very rough surface
+    float fade = 1.0 - smoothstep(0.3, 0.6, roughness);
+    return textureLod(u_SSRTexture, gl_FragCoord.xy / size, lod) * fade;
+}
+
 // ============================================================================
 // Constants
 // ============================================================================
...
         specularIBL = max(specularIBL, minReflection);
 
         // ----- Combine -----
+        // Chapter 49: where the screen has an answer, it replaces the environment map. It is light from the
+        // scene, so u_IBLIntensity does not scale it, and what the ray found needs no SSAO estimate
+        vec4 screen = SampleScreenReflection(roughness);
+        specularIBL *= 1.0 - screen.a;
         ambient = (kD_IBL * diffuseIBL + specularIBL) * ao * u_IBLIntensity;
+        ambient += screen.rgb * (F0 * envBRDF.x + envBRDF.y) * s.AO;
     }
     else
     {
```

Look at the last lines of the diff. The reflection takes the place of `specularIBL`, and gets the same factor from the BRDF table. But three things are different:

- **No `u_IBLIntensity`.** That slider says how bright the environment map is, and its default is 0.3. The pixel we found has its final brightness already. With the slider, the reflection of a white wall would be gray.
- **No SSAO.** SSAO estimates how much of the surroundings is hidden. For this one direction, we know what is there. The limit from Chapter 48, "Reflections are darkened too", is gone where the ray finds something.
- **But still `s.AO`.** The occlusion map of the material describes folds that exist only in the texture. The ray cannot see them.

The mipmap comes from the width of the reflection. The spread of the microfacets grows with the square of the roughness, as in $\alpha = roughness^2$ from **Chapter 36**. It is an angle, and an angle covers more pixels on a larger screen, so `size.y` is in the formula. `log2` turns a width in pixels into a mipmap, because each one halves the size. The factor 0.1 is chosen by eye.

`instanced.shader` does not change. It has no reflection that we could replace. Instanced objects appear in the reflections of others, but show none.

Texture unit 14 is `TextureSlots::Custom2` from Chapter 42.

---

## Step 4: Forward Paths

**Update `VizEngine/src/VizEngine/Renderer/RenderPassData.h`:**

```diff
 // Chapter 44: Light data replaced with LightManager pointer (SSBO-backed).
 // Chapter 47: The textures of the target framebuffer, for paths that build framebuffers of their own.
 // Chapter 48: SSAO, which each path runs as soon as it has depth and normals.
+// Chapter 49: SSR, at the same moment.
 
 #pragma once
 
...
 	class FullscreenQuad;
 	class LightManager;
 	class SSAOEffect;
+	class SSREffect;
 
 	/**
 	 * Output from the shadow mapping pass.
...
 		// Ambient occlusion (Chapter 48). Null when it is switched off
 		SSAOEffect* SSAO = nullptr;
 
+		// Screen-space reflections (Chapter 49). Null when they are switched off
+		SSREffect* SSR = nullptr;
+
 		// Lower hemisphere fallback
 		glm::vec3 LowerHemisphereColor = glm::vec3(0.15f, 0.15f, 0.2f);
 		float LowerHemisphereIntensity = 0.5f;
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.h`:**

```diff
 // Chapter 45: Uses the depth of the prepass when one ran.
 // Chapter 47: Helpers are protected, the deferred path draws some objects forward.
 // Chapter 48: Runs SSAO and passes the result to the lighting shaders.
+// Chapter 49: The same for SSR.
 
 #pragma once
 
...
 		void ComputeAmbientOcclusion(const RenderPassData& data,
 			const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals);
 
+		/**
+		 * Compute the screen-space reflections of this frame (Chapter 49). Call it before UploadLighting().
+		 * Without them, surfaces reflect only the environment map.
+		 */
+		void ComputeReflections(const RenderPassData& data,
+			const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals);
+
 	private:
 		/**
 		 * Give the ambient occlusion of this frame to a shader.
...
 		void UploadAmbientOcclusion(Shader& shader);
 
 		std::shared_ptr<Texture> m_AmbientOcclusion;  // This frame, may be null
+		std::shared_ptr<Texture> m_Reflections;       // The same
 
 		/**
 		 * Render opaque and instanced scene objects.
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff
 #include "ForwardRenderPath.h"
 #include "LightManager.h"
 #include "SSAOEffect.h"
+#include "SSREffect.h"
 #include "VizEngine/OpenGL/Commons.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Shader.h"
...
 	void ForwardRenderPath::OnDetach()
 	{
 		m_AmbientOcclusion.reset();
+		m_Reflections.reset();
 		m_IsValid = false;
 		VP_CORE_INFO("ForwardRenderPath detached");
 	}
...
 		if (!data.ScenePtr || !data.CameraPtr || !data.RendererPtr || !data.Material) return;
 		if (!data.TargetFramebuffer) return;
 
-		// SSAO draws into framebuffers of its own, so it comes before we bind ours (Chapter 48)
+		// SSAO and SSR draw into framebuffers of their own, so they come before we bind ours (Chapters 48, 49)
 		const bool hasPrepass = data.Prepass && data.Prepass->Valid;
-		ComputeAmbientOcclusion(data,
-			hasPrepass ? data.Prepass->DepthTexture : nullptr,
-			hasPrepass ? data.Prepass->NormalTexture : nullptr);
+		const std::shared_ptr<Texture> depth = hasPrepass ? data.Prepass->DepthTexture : nullptr;
+		const std::shared_ptr<Texture> normals = hasPrepass ? data.Prepass->NormalTexture : nullptr;
+		ComputeAmbientOcclusion(data, depth, normals);
+		ComputeReflections(data, depth, normals);
 
 		// Bind HDR framebuffer
 		data.TargetFramebuffer->Bind();
...
 			shader.SetFloat("u_MaxReflectionLOD", 4.0f);
 
 		UploadAmbientOcclusion(shader);
+
+		// Chapter 49
+		shader.SetBool("u_UseSSR", m_Reflections != nullptr);
+		if (m_Reflections)
+			m_Reflections->Bind(TextureSlots::Custom2);
 	}
 
 	void ForwardRenderPath::ComputeAmbientOcclusion(const RenderPassData& data,
...
 			m_AmbientOcclusion = data.SSAO->Process(*data.CameraPtr, *data.RendererPtr, *data.Quad, depth, normals);
 	}
 
+	void ForwardRenderPath::ComputeReflections(const RenderPassData& data,
+		const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals)
+	{
+		m_Reflections = nullptr;
+		if (data.SSR && data.Quad && depth && normals)
+			m_Reflections = data.SSR->Process(*data.CameraPtr, *data.RendererPtr, *data.Quad, depth, normals);
+	}
+
 	void ForwardRenderPath::UploadAmbientOcclusion(Shader& shader)
 	{
 		shader.SetBool("u_UseSSAO", m_AmbientOcclusion != nullptr);
...
 		auto& scene = *data.ScenePtr;
 		auto& renderer = *data.RendererPtr;
 
-		// The occlusion belongs to the opaque surface behind the glass, not to the glass (Chapter 48).
-		// This also leaves the shared shader without SSAO for whoever uses it next
+		// Occlusion and reflections belong to the opaque surface behind the glass, not to the glass
+		// (Chapters 48, 49). This also leaves the shared shader without them for whoever uses it next
 		auto shader = data.Material->GetShader();
 		shader->Bind();
 		shader->SetBool("u_UseSSAO", false);
+		shader->SetBool("u_UseSSR", false);
 
 		std::vector<size_t> transparentIndices;
 		for (size_t i = 0; i < scene.Size(); i++)
```

As with SSAO, `ExecuteTransparent()` switches the effect off. The reflection at a pixel of the glass was calculated for the surface behind it.

---

## Step 5: Deferred Path

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/DeferredRenderPath.h
 // Chapter 47: Deferred rendering. Materials go into a G-buffer, lighting happens in screen space.
 // Chapter 48: SSAO between the geometry pass and the lighting pass.
+// Chapter 49: SSR at the same place.
 
 #pragma once
 
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff
 
 		GeometryPass(data);
 		ComputeAmbientOcclusion(data, m_DepthTexture, m_NormalTexture);  // Chapter 48
+		ComputeReflections(data, m_DepthTexture, m_NormalTexture);       // Chapter 49
 		m_LightsCulled = CullLights(data, m_DepthTexture);
 		LightingPass(data);
 
```

The G-buffer has the roughness too, so this path could skip the ray for rough pixels. We leave that out, and keep one shader for all paths.

---

## Step 6: Wire SceneRenderer

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 44: Light ownership moved to LightManager (SSBO-backed, no fixed light cap).
 // Chapter 45: Optional depth/normal prepass before the main render path.
 // Chapter 46: The render path can be changed while the program runs.
 // Chapter 48: Owns the SSAO effect. The render paths run it when their depth and normals are ready.
+// Chapter 49: Owns the SSR effect too, and stores the lit scene for its next frame.
 
 #pragma once
 
...
 	class ShadowPass;
 	class DepthNormalPrepass;
 	class SSAOEffect;
+	class SSREffect;
 	class PostProcessPipeline;
 	class LightManager;
 	class Scene;
...
 	 * SceneRenderer orchestrates the full rendering pipeline:
 	 *   1. Shadow pass (shared)
 	 *   2. Depth/normal prepass (when the path or the application asks for it)
-	 *   3. Main render path (Forward / Forward+ / Deferred), including SSAO before the lighting
-	 *   4. Skybox
+	 *   3. Main render path (Forward / Forward+ / Deferred), including SSAO and SSR before the lighting
+	 *   4. Skybox, then store the color for the SSR of the next frame
 	 *   5. Transparent objects
 	 *   6. Stencil outlines
 	 *   7. Post-processing (Bloom -> Tone Mapping -> Color Grading)
...
 		bool GetEnableSSAO() const { return m_EnableSSAO; }
 		SSAOEffect* GetSSAO() { return m_SSAO.get(); }
 
+		// Screen-space reflections (Chapter 49). They replace a part of the IBL, so they need IBL,
+		// and depth and normals like SSAO
+		void SetEnableSSR(bool enable) { m_EnableSSR = enable; }
+		bool GetEnableSSR() const { return m_EnableSSR; }
+		SSREffect* GetSSR() { return m_SSR.get(); }
+
 		// HDR state
 		std::shared_ptr<Texture> GetHDRColorTexture() const { return m_HDRColorTexture; }
 		std::shared_ptr<Framebuffer> GetHDRFramebuffer() const { return m_HDRFramebuffer; }
...
 		bool m_EnableDepthPrepass = false;
 		std::unique_ptr<SSAOEffect> m_SSAO;                  // Chapter 48
 		bool m_EnableSSAO = true;
+		std::unique_ptr<SSREffect> m_SSR;                    // Chapter 49
+		bool m_EnableSSR = true;
 		std::unique_ptr<PostProcessPipeline> m_PostProcess;
 
 		RenderPathType m_CurrentPathType = RenderPathType::Forward;
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "ShadowPass.h"
 #include "DepthNormalPrepass.h"
 #include "SSAOEffect.h"
+#include "SSREffect.h"
 #include "PostProcessPipeline.h"
 #include "PBRMaterial.h"
 #include "LightManager.h"
...
 		// Create ambient occlusion (Chapter 48)
 		m_SSAO = std::make_unique<SSAOEffect>(width, height);
 
+		// Create screen-space reflections (Chapter 49)
+		m_SSR = std::make_unique<SSREffect>(width, height);
+
 		// Create post-processing pipeline
 		m_PostProcess = std::make_unique<PostProcessPipeline>(width, height);
 
...
 		const bool pathReady = m_ActivePath && m_ActivePath->IsValid();
 		PrepassOutput prepassOutput;
 		// A path with a G-buffer writes its own depth and normals (Chapter 47)
-		// SSAO needs depth and normals from one of the two (Chapter 48)
+		// SSAO and SSR need depth and normals from one of the two (Chapters 48, 49)
 		const bool useSSAO = m_EnableSSAO && m_SSAO && m_SSAO->IsValid();
+		const bool useIBL = m_UseIBL && m_IrradianceMap && m_PrefilteredMap && m_BRDFLut;
+		const bool useSSR = m_EnableSSR && useIBL && m_SSR && m_SSR->IsValid();
 		const bool wantsPrepass = pathReady && (m_ActivePath->NeedsDepthPrepass()
-			|| ((m_EnableDepthPrepass || useSSAO) && !m_ActivePath->ProvidesGBufferDepth()));
+			|| ((m_EnableDepthPrepass || useSSAO || useSSR) && !m_ActivePath->ProvidesGBufferDepth()));
 		if (wantsPrepass
 			&& m_DepthPrepass && m_DepthPrepass->IsValid())
 		{
...
 			passData.IrradianceMap = m_IrradianceMap;
 			passData.PrefilteredMap = m_PrefilteredMap;
 			passData.BRDFLut = m_BRDFLut;
-			passData.UseIBL = m_UseIBL && m_IrradianceMap && m_PrefilteredMap && m_BRDFLut;
+			passData.UseIBL = useIBL;
 			passData.IBLIntensity = m_IBLIntensity;
 			passData.Lights = m_LightManager.get();
 			passData.SSAO = useSSAO ? m_SSAO.get() : nullptr;
+			passData.SSR = useSSR ? m_SSR.get() : nullptr;
 			passData.LowerHemisphereColor = m_LowerHemisphereColor;
 			passData.LowerHemisphereIntensity = m_LowerHemisphereIntensity;
 			std::copy(std::begin(m_ClearColor), std::end(m_ClearColor), std::begin(passData.ClearColor));
...
 			m_Skybox->Render(camera);
 		}
 
+		// Keep this picture for the reflections of the next frame (Chapter 49). Glass and outlines are not
+		// in the depth buffer, so their color would stick to the surfaces behind them
+		if (useSSR && pathReady)
+			m_SSR->StoreFrame(*m_HDRColorTexture, camera);
+		else if (m_SSR)
+			m_SSR->ForgetFrame();
+
 		// =====================================================================
 		// 5. Transparent objects (same render path, blended over opaque + skybox)
 		// =====================================================================
...
 		if (m_SSAO)
 			m_SSAO->OnResize(width, height);
 
+		// Resize screen-space reflections (Chapter 49)
+		if (m_SSR)
+			m_SSR->OnResize(width, height);
+
 		// Resize render path
 		if (m_ActivePath)
 			m_ActivePath->OnResize(width, height);
```

**The moment of `StoreFrame()` matters.** The skybox is drawn, but the glass is not. Glass does not write depth. A ray that hits the wall behind the glass would read a color with the glass in it, and the glass would seem to stick to the wall. The price is that glass never appears in reflections.

**`ForgetFrame()`** belongs to frames without SSR. If you switch SSR off, walk to the other side of the scene and switch it on again, the stored picture is old, and the first frame must not use it.

**SSR needs IBL.** It replaces the reflection in the IBL part of the lighting, and uses the BRDF table from there. Without IBL there is nothing to replace.

---

## Step 7: Update SandboxApp

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine/Renderer/ShadowPass.h>
 #include <VizEngine/Renderer/DepthNormalPrepass.h>
 #include <VizEngine/Renderer/SSAOEffect.h>
+#include <VizEngine/Renderer/SSREffect.h>
 #include <VizEngine/Renderer/RenderPath.h>
 
 #include <algorithm>
...
 		auto& ground = m_Scene.Add(m_PlaneMesh, "Ground");
 		ground.ObjectTransform.Position = glm::vec3(0.0f, -1.0f, 0.0f);
 		ApplyMaterial(ground, m_Marble);
+		ground.Roughness = 0.3f;  // Polished, so that it reflects the objects (Chapter 49)
 
 		// Add a pyramid
 		auto& pyramid = m_Scene.Add(m_PyramidMesh, "Pyramid");
...
 			const bool ssaoNeedsPrepass = m_SceneRenderer->GetEnableSSAO() && !pathHasGBuffer;
 			if (ssaoNeedsPrepass && !pathNeedsPrepass)
 				uiManager.Text("On: SSAO needs it");
-			if (((enablePrepass && !pathHasGBuffer) || pathNeedsPrepass || ssaoNeedsPrepass) && prepass && prepass->IsValid())
+			const bool ssrNeedsPrepass = m_SceneRenderer->GetEnableSSR() && m_UseIBL && !pathHasGBuffer;
+			if (ssrNeedsPrepass && !pathNeedsPrepass)
+				uiManager.Text("On: SSR needs it");
+			if (((enablePrepass && !pathHasGBuffer) || pathNeedsPrepass || ssaoNeedsPrepass || ssrNeedsPrepass) && prepass && prepass->IsValid())
 			{
 				auto normals = prepass->GetNormalTexture();
 				float aspect = static_cast<float>(normals->GetWidth()) / static_cast<float>(normals->GetHeight());
...
 			uiManager.EndWindow();
 		}
 
+		// =========================================================================
+		// Screen-Space Reflections Panel (Chapter 49)
+		// =========================================================================
+		if (m_SceneRenderer && m_SceneRenderer->GetSSR())
+		{
+			auto* ssr = m_SceneRenderer->GetSSR();
+			uiManager.StartWindow("SSR");
+
+			bool enableSSR = m_SceneRenderer->GetEnableSSR();
+			if (uiManager.Checkbox("Enable SSR", &enableSSR))
+				m_SceneRenderer->SetEnableSSR(enableSSR);
+
+			int steps = ssr->GetStepCount();
+			float maxDistance = ssr->GetMaxDistance();
+			float thickness = ssr->GetThickness();
+
+			if (uiManager.SliderInt("Steps", &steps, 8, 256))
+				ssr->SetStepCount(steps);
+			if (uiManager.SliderFloat("Max Distance", &maxDistance, 1.0f, 50.0f))
+				ssr->SetMaxDistance(maxDistance);
+			if (uiManager.SliderFloat("Thickness", &thickness, 0.01f, 2.0f))
+				ssr->SetThickness(thickness);
+
+			if (!m_UseIBL)
+			{
+				uiManager.Text("Off: SSR replaces a part of the IBL");
+			}
+			else if (enableSSR && ssr->IsValid())
+			{
+				auto reflections = ssr->GetTexture();
+				float aspect = static_cast<float>(reflections->GetWidth()) / static_cast<float>(reflections->GetHeight());
+				uiManager.Image(
+					reinterpret_cast<void*>(static_cast<uintptr_t>(reflections->GetID())),
+					320.0f, 320.0f / aspect
+				);
+				uiManager.Text("What a mirror at each pixel would show");
+			}
+			uiManager.EndWindow();
+		}
+
 		// =========================================================================
 		// Render Path Panel (Chapter 46)
 		// =========================================================================
```

The marble gets a polish. The roughness map holds about 0.3 on average, and the factor 0.3 brings it down to about 0.09. The floor now also shows the highlights of the point lights as small bright spots.

---

## Step 8: Update Build Files

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Renderer/ShadowPass.cpp
     src/VizEngine/Renderer/DepthNormalPrepass.cpp
     src/VizEngine/Renderer/SSAOEffect.cpp
+    src/VizEngine/Renderer/SSREffect.cpp
     src/VizEngine/Renderer/PostProcessPipeline.cpp
     src/VizEngine/Renderer/ForwardRenderPath.cpp
     src/VizEngine/Renderer/ForwardPlusRenderPath.cpp
...
     src/VizEngine/Renderer/ShadowPass.h
     src/VizEngine/Renderer/DepthNormalPrepass.h
     src/VizEngine/Renderer/SSAOEffect.h
+    src/VizEngine/Renderer/SSREffect.h
     src/VizEngine/Renderer/PostProcessPipeline.h
     src/VizEngine/Renderer/ForwardRenderPath.h
     src/VizEngine/Renderer/ForwardPlusRenderPath.h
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

### Check it

1. **Look at the gold sphere.** Its lower half shows the marble with its shadow, and the bottle at the left edge.
2. **Toggle Enable SSR** in the **SSR** panel. Without it, the sphere shows only the environment map.
3. **Move the camera down**, close to the floor. The marble reflects the objects, and the reflection gets stronger the flatter you look. This is the Fresnel effect from Chapter 36: from above, a surface that is not metal reflects only about 4% of the light.
4. **Select the ground and move its Roughness slider** in the **Scene Objects** panel. The reflection gets blurred, and then gives way to the environment map.
5. **Move the camera so that an object leaves the screen.** Its reflection fades out with it.
6. **Move Steps down to 8.** Surprisingly little changes. Our objects are large, and the refinement still finds the exact place of each hit. Fewer steps mostly cost thin objects and clean edges.
7. **Switch the path.** The reflections stay the same in all three.

| SSR off | SSR on |
|---|---|
| ![The scene from a low camera: the gold sphere is brown in its lower half, and the marble shows no objects](../images/49-ssr-off.png) | ![The same view: the sphere shows the bright marble and its own shadow, and the floor has a soft reflection of the sphere and the bottle](../images/49-ssr-on.png) |

The sphere changes most, because metal reflects almost everything. On the marble, look below the bottle and the sphere.

![The SSR panel over the scene. Its preview is black, with the reflections of the floor in the sphere and of the sphere in the floor](../images/49-panel.png)

The preview in the panel shows the texture before the lighting uses it, as if every surface were a mirror. Black means that the ray found nothing. The sky is black too: a ray that reaches the background counts as a miss, because the environment map has the better answer.

To see the ray at work, you need a real mirror. The next pictures use a temporary change: the ground and the cube are smooth metal without textures.

![The ground and the cube as mirrors: the bottle, the sphere and the pyramid stand on their mirror images, and the sphere in the mirror shows the floor again](../images/49-mirror.png)

The mirror image of the sphere shows the floor, which shows the sphere. Each of these bounces came one frame after the other.

| Roughness 0.3 | Partly off screen |
|---|---|
| ![The mirror scene with a rougher floor: the mirror images of the bottle, the sphere and the pyramid are blurred](../images/49-mirror-rough.png) | ![The mirror scene with the camera turned down: the tip of the pyramid touches the upper edge of the screen, and in the mirror image the tip fades out](../images/49-off-screen.png) |

On the left, the lighting shader reads a smaller mipmap. On the right, the mirror image of the pyramid loses its tip, because the real tip is at the edge of the screen.

| Filtered depth | No thickness test |
|---|---|
| ![The mirror scene: the mirror image of the sphere has straight sides, like a tube, and the cube is covered with noise](../images/49-filtered-depth.png) | ![The same scene: the tube is there too, and the cube shows a bright wrong reflection](../images/49-no-thickness.png) |

Both pictures show a mistake on purpose. On the left, `DepthAt()` reads with `texture()` and finds the walls that do not exist. On the right, the thickness test always passes, so a ray that goes past behind the sphere counts as a hit.

### What does it cost?

GPU time of the whole scene at 1920x1080 on an NVIDIA RTX 5080, with SSAO on, from the camera of the pictures above:

| Path | SSR off | 32 steps | 64 steps | 128 steps |
|---|---|---|---|---|
| Forward | 0.57 ms | 0.89 ms | 1.04 ms | 1.31 ms |
| Forward+ | 0.60 ms | 0.92 ms | 1.07 ms | 1.35 ms |
| Deferred | 0.60 ms | 0.93 ms | 1.07 ms | 1.36 ms |

More than half of the extra time at 64 steps is there with 32 steps already. It is the same in all paths, because the work depends on the number of pixels and not on the scene. As with SSAO, many engines calculate SSR at half the resolution.

---

## Limits of the Method

- **Only what is on screen can be reflected.** A mirror that faces you should show you what is behind the camera. SSR cannot, and shows the environment map.
- **Only the visible side.** The mirror image of the duck should show its belly. The camera does not see the belly, so there is a gap or a wrong part of the duck.
- **The thickness is one number for everything.** Too small, and thin steps leave holes. Too large, and objects smear.
- **The blur is the same at every distance.** In reality, a reflection on a rough floor is sharp where the object touches the floor, and gets softer away from it. The mipmaps are also simple averages of squares, so small bright spots become blocks.
- **Glass** neither shows screen-space reflections nor appears in them.
- **64 steps are 64 steps.** On a long ray, thin objects between two steps are missed. There are two better ways to walk: a DDA visits every pixel on the line, and Hi-Z uses a pyramid of smaller depth buffers to jump over empty space. Both use the same line in screen space as we do.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Mirror images are stretched into tubes | The depth is filtered, or there is no thickness test | Read the depth with `texelFetch()`; test the thickness after the refinement |
| Reflections full of holes with few **Steps** | The thickness is tested at the step, not at the refined point | Halve the interval first |
| Flat surfaces reflect themselves in a dotted pattern | The ray hits the surface it starts from | Start it above the surface, by a distance that follows the size of a pixel |
| Reflections are pale, and dark objects have none | SSR is added to the reflection of the environment map | Multiply `specularIBL` with `1 - screen.a` first |
| Reflections are too dark | `u_IBLIntensity` scales them | Add them after that factor |
| Glass seems painted on the walls in reflections | The color was stored after the transparent objects | Store it before `ExecuteTransparent()` |
| A wrong picture flashes when SSR is switched on | The stored frame is old | Call `ForgetFrame()` in every frame without SSR |

---

## Milestone

**Chapter 49 Complete — Screen-Space Reflections**

At this point, your engine has:

**Reflections of the scene itself**, found by following a ray through the depth buffer.

**One reflection per pixel, never two**: the screen where it has an answer, the environment map everywhere else.

**An effect that uses the last frame**, with reprojection for a moving camera.

**The same picture in all three paths**, because the ray needs only depth and normals.

---

## Exercises

1. **See the work.** Count the steps in `Trace()`, and show the number as a color instead of the reflection: dark for few steps, bright for many. *Check:* make the ground smooth metal first, or you hardly see the colors. Find out which parts of the picture are the most expensive. Are these the parts with the best reflections?
2. **Sharp near, soft far.** Our blur is the same at every distance. Store the length of the ray together with the reflection, and choose a sharper level of the mipmaps where the ray is short. Think about where you can store it, because all four channels of the texture are in use. *Check:* on a rough floor, the mirror image of an object is sharp where the two touch, and gets softer with the height.

---

## What's Next

You now have three render paths that give the same picture, and two effects that run in each of them. Which path should you use, and how do you find out?

**Chapter 50: Render Path Comparison** puts two paths next to each other in one window, and measures what each part of a frame costs on the GPU.

> **Next:** [Chapter 50: Render Path Comparison](50_RenderPathComparison.md)

> **Previous:** [Chapter 48: SSAO](48_SSAO.md)

> **Index:** [Table of Contents](INDEX.md)
