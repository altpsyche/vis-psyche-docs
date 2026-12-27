\newpage

# Chapter 48: SSAO

Ambient light comes from all directions, so a corner should receive less of it than an open floor. Screen-space ambient occlusion estimates how much, using only the depth and the normals of the image.

---

## Introduction

In **Chapter 38**, the environment map gave us ambient light from every direction. The shader assumes that all of it arrives. Where a ball touches the floor, the ball hides most of the sky, but the floor under it is as bright as anywhere else. The objects seem to float.

The occlusion maps from Chapter 42b do not help. They come with a model and know only the folds of that model, not the objects standing next to it.

**This chapter's solution**: for each pixel, look at the depth buffer around it. If many points close above the surface are hidden behind something, little ambient light gets in. This is **SSAO**, screen-space ambient occlusion.

It is an estimate. The depth buffer contains only what the camera sees, so anything off screen or behind another object is unknown. The result is still convincing, and the cost does not depend on the number of objects.

---

## What We're Building

| Class / File | Description |
|---|---|
| **view_position.glsl** | Position of a pixel in view space, from its depth. |
| **ssao.shader** | Tests points above the surface against the depth buffer. |
| **ssao_blur.shader** | Removes the noise, but keeps object edges sharp. |
| **SSAOEffect** | Runs both passes. |
| **pbr_lighting.glsl**, **instanced.shader** update | Multiply the ambient light with the result. |
| **ForwardRenderPath**, **DeferredRenderPath** update | Run the effect as soon as depth and normals exist. |
| **SceneRenderer** update | Owns the effect and turns the prepass on for it. |
| **SandboxApp** update | An "SSAO" panel. |

---

## Background

### Ambient occlusion

Put a hemisphere over a point on a surface. Ambient occlusion is the share of the light from this hemisphere that arrives:

$$AO = \frac{1}{\pi} \int_{\Omega} V(\omega)\,(n \cdot \omega)\,d\omega$$

$V$ is 1 if the direction $\omega$ is open and 0 if something blocks it. The factor $n \cdot \omega$ is the same as in all our lighting: light from the side counts less.

An open floor has $AO = 1$. In the corner between a floor and a wall, half of the hemisphere is blocked.

### Testing with the depth buffer

We cannot send rays through the scene. But we can place points inside the hemisphere and ask for each one: is it hidden from the camera?

```
   camera
      \                ┌──────────
       \      S1 o     │  o S2          S1: nothing in front of it, open
        \              │                S2: behind the wall, occluded
         \             │
   ───────────────P────┘
```

For each sample point $S$:

1. Project $S$ onto the screen.
2. Read the depth there, and calculate the position of the surface that the camera sees.
3. If this surface is closer to the camera than $S$, count $S$ as occluded.

All of this happens in **view space**, where the camera is at the origin and looks along $-z$. "Closer to the camera" is then a comparison of two $z$ values.

### Which points?

The samples should follow the factor $n \cdot \omega$, with more of them near the normal. Then a plain average gives the integral. A simple trick does this: spread points evenly over a disk, and lift them straight up onto the hemisphere. We use the golden angle spiral that already placed the small lights in Chapter 46.

The points also need different distances from the center. We put more of them close to it, because near objects matter most.

### Few samples and a blur

With 16 samples and the same 16 points everywhere, you would see 16 copies of each edge. So each pixel rotates the points around its normal. We use 16 rotation angles, arranged in a block of 4x4 pixels that repeats over the screen.

This turns the copies into a fine pattern. Since the pattern repeats every four pixels, a blur over 4x4 pixels sees each of the 16 rotations exactly once, and the result is close to that of 16 x 16 samples.

The blur must not mix two objects, or the dark area under a ball would bleed onto the ball. It is a **bilateral blur**: a neighbor counts only if it lies on the same surface.

### Where the result goes

A common shortcut is to multiply the finished image with the AO. This is wrong: sunlight that reaches a corner does not get weaker because the sky is hidden. Direct light has its own test, the shadow map. AO belongs to the ambient term alone.

So the AO must exist **before** the lighting runs, and each path has depth and normals at a different time:

```mermaid
flowchart LR
    subgraph forward["Forward, Forward+"]
        prepass["Prepass: depth, normals"] --> ssao1["SSAO"] --> main["Main pass reads the AO"]
    end
    subgraph deferred["Deferred"]
        geometry["Geometry pass: depth, normals, material"] --> ssao2["SSAO"] --> lighting["Lighting pass reads the AO"]
    end
```

This is why SSAO is not a part of `PostProcessPipeline`. The render paths call it.

---

## Step 1: Positions in View Space

Both shaders of this chapter need the position of a pixel, so it goes into a file to include, as in Chapter 47.

**Create `VizEngine/src/resources/shaders/view_position.glsl`:**

```glsl
// Chapter 48: view-space position and normal of a pixel, for screen-space effects.
// Included by ssao.shader and ssao_blur.shader. The includer brings the #version line.

layout(binding = 1) uniform sampler2D u_NormalTexture;   // World space, w = 0 for the background
layout(binding = 12) uniform sampler2D u_DepthTexture;

uniform mat4 u_View;
uniform mat4 u_InvProjection;

// The camera is at the origin and looks along -z, so a larger z is closer to the camera
vec3 ViewPosition(vec2 uv)
{
    float depth = texture(u_DepthTexture, uv).r;
    vec4 position = u_InvProjection * vec4(vec3(uv, depth) * 2.0 - 1.0, 1.0);
    return position.xyz / position.w;
}
```

This is the calculation from the deferred lighting pass, but with the inverse of the projection alone. Without the view matrix in it, the result stays in view space.

We read the depth with `texture()`, not with `texelFetch()`. The samples land between pixels, and the depth texture is filtered linearly. After the perspective division, the depth of a flat surface changes linearly over the screen, so on a flat surface the filtered value is the right one.

---

## Step 2: The Occlusion Shader

**Create `VizEngine/src/resources/shaders/ssao.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 48: how much of the hemisphere above each pixel is open
layout(location = 0) in vec3 aPos;

void main()
{
    gl_Position = vec4(aPos, 1.0);
}


#shader fragment
#version 460 core

out float Occlusion;  // 1 = open, 0 = fully occluded

#include "view_position.glsl"

#define MAX_SAMPLES 64   // Must match SSAOEffect::MaxSamples

uniform mat4 u_Projection;
uniform vec3 u_Samples[MAX_SAMPLES];  // Points in the unit hemisphere around +z
uniform int u_SampleCount;
uniform float u_Radius;               // World units
uniform float u_Bias;                 // World units
uniform float u_Power;

const float PI = 3.14159265359;

// 16 different rotations, one for each pixel of a 4x4 block. Neighbors get very different ones
const int ROTATION[16] = int[](
     0,  8,  2, 10,
    12,  4, 14,  6,
     3, 11,  1,  9,
    15,  7, 13,  5
);

void main()
{
    ivec2 pixel = ivec2(gl_FragCoord.xy);
    vec4 normal = texelFetch(u_NormalTexture, pixel, 0);
    if (normal.w < 0.5)
    {
        Occlusion = 1.0;  // Background
        return;
    }

    vec2 uv = gl_FragCoord.xy / vec2(textureSize(u_DepthTexture, 0));
    vec3 P = ViewPosition(uv);
    vec3 N = normalize(mat3(u_View) * normal.xyz);

    // Any two directions in the surface will do, since we rotate them anyway
    vec3 axis = abs(N.z) < 0.9 ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0);
    vec3 X = normalize(cross(axis, N));
    vec3 Y = cross(N, X);

    float angle = float(ROTATION[(pixel.y % 4) * 4 + pixel.x % 4]) / 16.0 * 2.0 * PI;
    vec3 T = cos(angle) * X + sin(angle) * Y;
    vec3 B = cross(N, T);
    mat3 TBN = mat3(T, B, N);

    float occluded = 0.0;
    for (int i = 0; i < u_SampleCount; ++i)
    {
        vec3 S = P + TBN * u_Samples[i] * u_Radius;

        // Where is this point on the screen?
        vec4 clip = u_Projection * vec4(S, 1.0);
        if (clip.w <= 0.0)
            continue;  // Behind the camera
        vec2 sampleUV = clip.xy / clip.w * 0.5 + 0.5;
        if (any(lessThan(sampleUV, vec2(0.0))) || any(greaterThan(sampleUV, vec2(1.0))))
            continue;  // Off screen: we know nothing, so it counts as open

        // The surface we see there hides the point if it is closer to the camera
        float surfaceZ = ViewPosition(sampleUV).z;
        if (surfaceZ < S.z + u_Bias)
            continue;

        // A surface far in front of P is another object, not something that covers P
        occluded += smoothstep(0.0, 1.0, u_Radius / max(abs(P.z - surfaceZ), 0.0001));
    }

    Occlusion = pow(1.0 - occluded / float(u_SampleCount), u_Power);
}
```

Some details:

- **The normal is in world space**, both in the prepass and in the G-buffer. `mat3(u_View)` rotates it into view space.
- **`TBN` stands the hemisphere on the surface.** It is built like the one for normal maps in Chapter 34, but any tangent will do.
- **The range check.** Without it, the duck would darken the floor many meters behind it. `u_Radius / distance` is at least 1 for a surface within the radius and goes to 0 beyond it.
- **The bias** protects against rounding and against curved surfaces that hide their own points. The filtered depth makes this problem small, so a small value is enough.
- **`u_Power`** has no physical meaning. It makes the effect stronger or weaker.

---

## Step 3: The Blur

**Create `VizEngine/src/resources/shaders/ssao_blur.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 48: removes the 4x4 pattern of ssao.shader, but does not blur across object edges
layout(location = 0) in vec3 aPos;

void main()
{
    gl_Position = vec4(aPos, 1.0);
}


#shader fragment
#version 460 core

out float Occlusion;

#include "view_position.glsl"

layout(binding = 0) uniform sampler2D u_OcclusionTexture;
uniform float u_MaxDistance;  // Points further than this from our surface do not count

void main()
{
    ivec2 pixel = ivec2(gl_FragCoord.xy);
    ivec2 size = textureSize(u_OcclusionTexture, 0);
    vec4 normal = texelFetch(u_NormalTexture, pixel, 0);
    if (normal.w < 0.5)
    {
        Occlusion = 1.0;
        return;
    }

    vec3 P = ViewPosition(gl_FragCoord.xy / vec2(size));
    vec3 N = normalize(mat3(u_View) * normal.xyz);

    float sum = 0.0;
    float weightSum = 0.0;
    for (int y = -2; y <= 2; ++y)
    {
        for (int x = -2; x <= 2; ++x)
        {
            ivec2 other = clamp(pixel + ivec2(x, y), ivec2(0), size - 1);

            // Half weight on the border: 0.5 + 1 + 1 + 1 + 0.5 = 4 pixels, the size of the pattern
            float weight = (abs(x) == 2 ? 0.5 : 1.0) * (abs(y) == 2 ? 0.5 : 1.0);

            // Distance to the plane of our surface, so a floor seen at a flat angle still counts as one surface
            vec3 Q = ViewPosition((vec2(other) + 0.5) / vec2(size));
            weight *= max(1.0 - abs(dot(N, Q - P)) / u_MaxDistance, 0.0);

            sum += texelFetch(u_OcclusionTexture, other, 0).r * weight;
            weightSum += weight;
        }
    }

    // Our own pixel always has weight 1, so this never divides by zero
    Occlusion = sum / weightSum;
}
```

A blur of exactly four pixels has no center pixel, so the result would move by half a pixel. We read five and give the outer two half the weight. That is still the width of the pattern, and it is symmetric.

To find out whether a neighbor is on the same surface, comparing the depths is not enough. On a floor seen at a flat angle, two neighboring pixels can be far apart. Instead we measure the distance from the neighbor to the **plane** through our own point. For all pixels of a flat floor it is zero.

---

## Step 4: SSAOEffect

The class follows the pattern of `Bloom` and `DepthNormalPrepass`: its own framebuffers and shaders, and a `Process()` that returns a texture.

**Create `VizEngine/src/VizEngine/Renderer/SSAOEffect.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/SSAOEffect.h
// Chapter 48: Screen-space ambient occlusion from the depth and normals of the opaque objects.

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
	 * Estimates how much ambient light reaches each pixel.
	 *
	 * The result is not an image to blend over the scene. The lighting shaders read it and
	 * multiply only their ambient term with it, so it must be ready before the lighting starts.
	 */
	class VizEngine_API SSAOEffect
	{
	public:
		// Must match MAX_SAMPLES in ssao.shader
		static constexpr int MaxSamples = 64;

		SSAOEffect(int width, int height);
		~SSAOEffect() = default;

		/**
		 * @param depth Finished depth of the opaque objects
		 * @param normals World-space normals, alpha 0 for the background
		 * @return One channel, 1 = open and 0 = occluded, or null on failure. Belongs to this object
		 */
		std::shared_ptr<Texture> Process(const Camera& camera, Renderer& renderer, FullscreenQuad& quad,
			const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals);

		void OnResize(int width, int height);

		// Settings
		void SetRadius(float radius) { m_Radius = glm::max(radius, 0.01f); }
		void SetBias(float bias) { m_Bias = glm::max(bias, 0.0f); }
		void SetPower(float power) { m_Power = glm::max(power, 0.0f); }
		void SetSampleCount(int count);
		void SetEnableBlur(bool enable) { m_EnableBlur = enable; }

		float GetRadius() const { return m_Radius; }
		float GetBias() const { return m_Bias; }
		float GetPower() const { return m_Power; }
		int GetSampleCount() const { return m_SampleCount; }
		bool GetEnableBlur() const { return m_EnableBlur; }

		/**
		 * The texture Process() returned last (for debug views).
		 */
		std::shared_ptr<Texture> GetTexture() const { return m_EnableBlur ? m_BlurTexture : m_RawTexture; }

		bool IsValid() const { return m_IsValid; }

	private:
		bool CreateFramebuffers(int width, int height);

		/**
		 * Compute the sample points and send them to the shader.
		 */
		void UploadSamples();

		std::shared_ptr<Shader> m_Shader;
		std::shared_ptr<Shader> m_BlurShader;

		std::shared_ptr<Framebuffer> m_RawFramebuffer;
		std::shared_ptr<Framebuffer> m_BlurFramebuffer;
		std::shared_ptr<Texture> m_RawTexture;
		std::shared_ptr<Texture> m_BlurTexture;

		float m_Radius = 1.0f;    // World units
		float m_Bias = 0.02f;     // World units
		float m_Power = 1.5f;     // Above 1 makes the occlusion stronger
		int m_SampleCount = 16;
		bool m_EnableBlur = true;

		bool m_IsValid = false;
	};
}
```

**Create `VizEngine/src/VizEngine/Renderer/SSAOEffect.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/SSAOEffect.cpp

#include "SSAOEffect.h"
#include "VizEngine/OpenGL/Commons.h"
#include "VizEngine/OpenGL/Framebuffer.h"
#include "VizEngine/OpenGL/FullscreenQuad.h"
#include "VizEngine/OpenGL/Renderer.h"
#include "VizEngine/OpenGL/Shader.h"
#include "VizEngine/OpenGL/Texture.h"
#include "VizEngine/Core/Camera.h"
#include "VizEngine/Log.h"

#include <glad/glad.h>
#include <cmath>
#include <exception>
#include <string>

namespace VizEngine
{
	SSAOEffect::SSAOEffect(int width, int height)
	{
		try
		{
			m_Shader = std::make_shared<Shader>("resources/shaders/ssao.shader");
			m_BlurShader = std::make_shared<Shader>("resources/shaders/ssao_blur.shader");
		}
		catch (const std::exception& e)
		{
			VP_CORE_ERROR("SSAOEffect: Failed to load shaders: {}", e.what());
			return;
		}

		UploadSamples();

		m_IsValid = CreateFramebuffers(width, height);
		if (m_IsValid)
			VP_CORE_INFO("SSAOEffect created: {}x{}, {} samples", width, height, m_SampleCount);
	}

	bool SSAOEffect::CreateFramebuffers(int width, int height)
	{
		// One value between 0 and 1 per pixel, so 8 bits in one channel are enough
		m_RawTexture = std::make_shared<Texture>(width, height, GL_R8, GL_RED, GL_UNSIGNED_BYTE);
		m_BlurTexture = std::make_shared<Texture>(width, height, GL_R8, GL_RED, GL_UNSIGNED_BYTE);

		m_RawFramebuffer = std::make_shared<Framebuffer>(width, height);
		m_RawFramebuffer->AttachColorTexture(m_RawTexture, 0);
		m_BlurFramebuffer = std::make_shared<Framebuffer>(width, height);
		m_BlurFramebuffer->AttachColorTexture(m_BlurTexture, 0);

		const bool complete = m_RawFramebuffer->IsComplete() && m_BlurFramebuffer->IsComplete();
		m_BlurFramebuffer->Unbind();

		if (!complete)
			VP_CORE_ERROR("SSAOEffect: Framebuffers not complete!");
		return complete;
	}

	void SSAOEffect::OnResize(int width, int height)
	{
		if (!m_Shader || !m_BlurShader) return;
		m_IsValid = CreateFramebuffers(width, height);
	}

	void SSAOEffect::SetSampleCount(int count)
	{
		count = glm::clamp(count, 1, MaxSamples);
		if (count == m_SampleCount) return;

		m_SampleCount = count;
		if (m_Shader)
			UploadSamples();
	}

	void SSAOEffect::UploadSamples()
	{
		m_Shader->Bind();
		m_Shader->SetInt("u_SampleCount", m_SampleCount);

		for (int i = 0; i < m_SampleCount; ++i)
		{
			// Direction: spread points evenly over a disk in a spiral, then lift them onto the hemisphere.
			// This gives more directions near the normal, where the surface receives more light
			const float u = (i + 0.5f) / static_cast<float>(m_SampleCount);
			const float angle = i * 2.39996f;  // Golden angle
			const float r = std::sqrt(u);
			const glm::vec3 direction(r * std::cos(angle), r * std::sin(angle), std::sqrt(1.0f - u));

			// Length: 1/2, 1/4, 3/4, 1/8, ... (the bits of i mirrored at the point), so that near and
			// far points are mixed over all directions
			float t = 0.0f;
			float digit = 0.5f;
			for (int bits = i + 1; bits > 0; bits /= 2, digit *= 0.5f)
				t += (bits % 2) * digit;

			// Squared: more points close to the pixel, where occluders matter most
			const float length = glm::mix(0.1f, 1.0f, t * t);

			m_Shader->SetVec3("u_Samples[" + std::to_string(i) + "]", direction * length);
		}
	}

	std::shared_ptr<Texture> SSAOEffect::Process(const Camera& camera, Renderer& renderer, FullscreenQuad& quad,
		const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals)
	{
		if (!m_IsValid || !depth || !normals) return nullptr;

		const glm::mat4 projection = camera.GetProjectionMatrix();
		const glm::mat4 inverseProjection = glm::inverse(projection);

		renderer.DisableDepthTest();
		normals->Bind(TextureSlots::Normal);
		depth->Bind(TextureSlots::Custom0);

		// Pass 1: occlusion, with a different rotation in each pixel of a 4x4 block
		m_RawFramebuffer->Bind();
		m_Shader->Bind();
		m_Shader->SetMatrix4fv("u_View", camera.GetViewMatrix());
		m_Shader->SetMatrix4fv("u_Projection", projection);
		m_Shader->SetMatrix4fv("u_InvProjection", inverseProjection);
		m_Shader->SetFloat("u_Radius", m_Radius);
		m_Shader->SetFloat("u_Bias", m_Bias);
		m_Shader->SetFloat("u_Power", m_Power);
		quad.Render();

		// Pass 2: average each 4x4 block, but only over pixels of the same surface
		if (m_EnableBlur)
		{
			m_BlurFramebuffer->Bind();
			m_BlurShader->Bind();
			m_BlurShader->SetMatrix4fv("u_View", camera.GetViewMatrix());
			m_BlurShader->SetMatrix4fv("u_InvProjection", inverseProjection);
			m_BlurShader->SetFloat("u_MaxDistance", 0.2f * m_Radius);
			m_RawTexture->Bind(TextureSlots::Albedo);
			quad.Render();
			m_RawTexture->Unbind();
		}

		// Both are attachments of other passes
		for (int slot : { TextureSlots::Normal, TextureSlots::Custom0 })
		{
			glActiveTexture(GL_TEXTURE0 + slot);
			glBindTexture(GL_TEXTURE_2D, 0);
		}

		m_RawFramebuffer->Unbind();
		renderer.EnableDepthTest();
		return GetTexture();
	}
}
```

- **The sample points are uploaded only when their number changes.** A shader program keeps its uniforms.
- **The depth texture is not attached here.** It belongs to the HDR framebuffer or the G-buffer, and neither is bound while we read it. So there is no feedback loop.
- **Both input textures are unbound at the end**, because the next passes draw into the framebuffers they are attached to.

---

## Step 5: Use It in the Lighting

**Update `VizEngine/src/resources/shaders/pbr_lighting.glsl`:**

```diff
 uniform vec3 u_LowerHemisphereColor;  // Color for reflections pointing below horizon
 uniform float u_LowerHemisphereIntensity;  // Blend intensity (0 = off, 1 = full)
 
+// ============================================================================
+// Screen-Space Ambient Occlusion (Chapter 48)
+// ============================================================================
+layout(binding = 13) uniform sampler2D u_SSAOTexture;  // Same size as the screen
+uniform bool u_UseSSAO;
+
 // ============================================================================
 // Constants
 // ============================================================================
...
     float roughness = s.Roughness;
     float ao = s.AO;
 
+    // Chapter 48: the AO map knows the small folds of one material, SSAO knows the objects around it.
+    // Both reduce only the ambient light below
+    if (u_UseSSAO)
+        ao *= texelFetch(u_SSAOTexture, ivec2(gl_FragCoord.xy), 0).r;
+
     // Calculate F0 (base reflectivity)
     // Dielectrics: 0.04 (approximately 4% reflectivity)
     // Metals: use albedo as F0 (tinted reflections)
```

`ao` was already a factor of the ambient term and of nothing else. Direct and emissive light are added separately, so a glowing display in a dark corner keeps its brightness. Because all paths share this file since Chapter 47, one change covers `defaultlit.shader` and `deferred_lighting.shader`.

Instanced objects have a lighting model of their own, so they need the same lines.

**Update `VizEngine/src/resources/shaders/instanced.shader`:**

```diff
 uniform vec3 u_ViewPos;
 uniform vec3 u_ObjectColor;
 
+// Chapter 48: ambient occlusion, as in pbr_lighting.glsl
+layout(binding = 13) uniform sampler2D u_SSAOTexture;
+uniform bool u_UseSSAO;
+
 void main()
 {
     vec3 N = normalize(v_Normal);
...
 
     // Ambient
     vec3 ambient = 0.15 * u_ObjectColor;
+    if (u_UseSSAO)
+        ambient *= texelFetch(u_SSAOTexture, ivec2(gl_FragCoord.xy), 0).r;
 
     // Diffuse (Lambertian)
     float diff = max(dot(N, L), 0.0);
```

Texture unit 13 is `TextureSlots::Custom1` from Chapter 42.

---

## Step 6: Forward Paths

The effect travels to the paths in `RenderPassData`.

**Update `VizEngine/src/VizEngine/Renderer/RenderPassData.h`:**

```diff
 // Chapter 43: Shared data structures for the multi-pass rendering pipeline.
 // Chapter 44: Light data replaced with LightManager pointer (SSBO-backed).
 // Chapter 47: The textures of the target framebuffer, for paths that build framebuffers of their own.
+// Chapter 48: SSAO, which each path runs as soon as it has depth and normals.
 
 #pragma once
 
...
 	class Skybox;
 	class FullscreenQuad;
 	class LightManager;
+	class SSAOEffect;
 
 	/**
 	 * Output from the shadow mapping pass.
...
 		// Upload() and Bind() called by SceneRenderer before Execute().
 		LightManager* Lights = nullptr;
 
+		// Ambient occlusion (Chapter 48). Null when it is switched off
+		SSAOEffect* SSAO = nullptr;
+
 		// Lower hemisphere fallback
 		glm::vec3 LowerHemisphereColor = glm::vec3(0.15f, 0.15f, 0.2f);
 		float LowerHemisphereIntensity = 0.5f;
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.h`:**

```diff
 // Chapter 43: Forward rendering strategy (refactored from SandboxApp).
 // Chapter 45: Uses the depth of the prepass when one ran.
 // Chapter 47: Helpers are protected, the deferred path draws some objects forward.
+// Chapter 48: Runs SSAO and passes the result to the lighting shaders.
 
 #pragma once
 
...
 		 */
 		void RenderInstancedObjects(const RenderPassData& data);
 
+		/**
+		 * Compute the ambient occlusion of this frame (Chapter 48). Call it before UploadLighting().
+		 * Without SSAO, depth or normals there is none, and ambient light is not reduced.
+		 */
+		void ComputeAmbientOcclusion(const RenderPassData& data,
+			const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals);
+
 	private:
+		/**
+		 * Give the ambient occlusion of this frame to a shader.
+		 */
+		void UploadAmbientOcclusion(Shader& shader);
+
+		std::shared_ptr<Texture> m_AmbientOcclusion;  // This frame, may be null
 
 		/**
 		 * Render opaque and instanced scene objects.
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff
 
 #include "ForwardRenderPath.h"
 #include "LightManager.h"
+#include "SSAOEffect.h"
+#include "VizEngine/OpenGL/Commons.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Shader.h"
 #include "VizEngine/OpenGL/Texture.h"
...
 
 	void ForwardRenderPath::OnDetach()
 	{
+		m_AmbientOcclusion.reset();
 		m_IsValid = false;
 		VP_CORE_INFO("ForwardRenderPath detached");
 	}
...
 		if (!data.ScenePtr || !data.CameraPtr || !data.RendererPtr || !data.Material) return;
 		if (!data.TargetFramebuffer) return;
 
+		// SSAO draws into framebuffers of its own, so it comes before we bind ours (Chapter 48)
+		const bool hasPrepass = data.Prepass && data.Prepass->Valid;
+		ComputeAmbientOcclusion(data,
+			hasPrepass ? data.Prepass->DepthTexture : nullptr,
+			hasPrepass ? data.Prepass->NormalTexture : nullptr);
+
 		// Bind HDR framebuffer
 		data.TargetFramebuffer->Bind();
 
 		// After a prepass (Chapter 45) the depth is already final: keep it, and shade only the
 		// fragments that match it. GL_LESS would reject every one of them
-		const bool hasPrepass = data.Prepass && data.Prepass->Valid;
 		if (hasPrepass)
 		{
 			data.RendererPtr->ClearColor(data.ClearColor);
...
 		shader.SetFloat("u_IBLIntensity", iblValid ? data.IBLIntensity : 0.0f);
 		if (iblValid)
 			shader.SetFloat("u_MaxReflectionLOD", 4.0f);
+
+		UploadAmbientOcclusion(shader);
+	}
+
+	void ForwardRenderPath::ComputeAmbientOcclusion(const RenderPassData& data,
+		const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals)
+	{
+		m_AmbientOcclusion = nullptr;
+		if (data.SSAO && data.Quad && depth && normals)
+			m_AmbientOcclusion = data.SSAO->Process(*data.CameraPtr, *data.RendererPtr, *data.Quad, depth, normals);
+	}
+
+	void ForwardRenderPath::UploadAmbientOcclusion(Shader& shader)
+	{
+		shader.SetBool("u_UseSSAO", m_AmbientOcclusion != nullptr);
+		if (m_AmbientOcclusion)
+			m_AmbientOcclusion->Bind(TextureSlots::Custom1);
 	}
 
 	void ForwardRenderPath::RenderOpaqueObjects(const RenderPassData& data)
...
 		auto& scene = *data.ScenePtr;
 		auto& renderer = *data.RendererPtr;
 
+		// The occlusion belongs to the opaque surface behind the glass, not to the glass (Chapter 48).
+		// This also leaves the shared shader without SSAO for whoever uses it next
+		auto shader = data.Material->GetShader();
+		shader->Bind();
+		shader->SetBool("u_UseSSAO", false);
+
 		std::vector<size_t> transparentIndices;
 		for (size_t i = 0; i < scene.Size(); i++)
 		{
...
 				transparentIndices.push_back(i);
 		}
 
-		// Lighting uniforms are still set from Execute()
+		// The other lighting uniforms are still set from Execute()
 		// Sort and render transparent objects back-to-front
 		if (!transparentIndices.empty())
 		{
...
 		}
 
 		shader.SetVec3("u_ObjectColor", glm::vec3(obj.Color));
+		UploadAmbientOcclusion(shader);
 
 		obj.MeshPtr->Bind();
 		renderer.DrawInstanced(
```

`ForwardPlusRenderPath` needs no change. Its `Execute()` culls the lights and then calls this one.

The change in `ExecuteTransparent()` is easy to forget. Glass is not in the depth buffer. The AO at its pixels was calculated for the wall behind it, and with it you would see dark corners painted on the glass.

---

## Step 7: Deferred Path

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/DeferredRenderPath.h
 // Chapter 47: Deferred rendering. Materials go into a G-buffer, lighting happens in screen space.
+// Chapter 48: SSAO between the geometry pass and the lighting pass.
 
 #pragma once
 
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff
 		auto& renderer = *data.RendererPtr;
 
 		GeometryPass(data);
+		ComputeAmbientOcclusion(data, m_DepthTexture, m_NormalTexture);  // Chapter 48
 		m_LightsCulled = CullLights(data, m_DepthTexture);
 		LightingPass(data);
 
```

One line is enough. The lighting pass calls `UploadLighting()`, which passes the AO on. The normals of the G-buffer have the format of the prepass, so `SSAOEffect` cannot tell them apart.

---

## Step 8: Wire SceneRenderer

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Composes shadow pass, render path, and post-processing into a single Render() call.
 // Chapter 44: Light ownership moved to LightManager (SSBO-backed, no fixed light cap).
 // Chapter 45: Optional depth/normal prepass before the main render path.
 // Chapter 46: The render path can be changed while the program runs.
+// Chapter 48: Owns the SSAO effect. The render paths run it when their depth and normals are ready.
 
 #pragma once
 
...
 	class RenderPath;
 	class ShadowPass;
 	class DepthNormalPrepass;
+	class SSAOEffect;
 	class PostProcessPipeline;
 	class LightManager;
 	class Scene;
...
 	 * SceneRenderer orchestrates the full rendering pipeline:
 	 *   1. Shadow pass (shared)
 	 *   2. Depth/normal prepass (when the path or the application asks for it)
-	 *   3. Main render path (Forward / Forward+ / Deferred)
+	 *   3. Main render path (Forward / Forward+ / Deferred), including SSAO before the lighting
 	 *   4. Skybox
 	 *   5. Transparent objects
 	 *   6. Stencil outlines
...
 		bool GetEnableDepthPrepass() const { return m_EnableDepthPrepass; }
 		DepthNormalPrepass* GetDepthPrepass() { return m_DepthPrepass.get(); }
 
+		// Ambient occlusion (Chapter 48). For a path without a G-buffer it also turns the prepass on
+		void SetEnableSSAO(bool enable) { m_EnableSSAO = enable; }
+		bool GetEnableSSAO() const { return m_EnableSSAO; }
+		SSAOEffect* GetSSAO() { return m_SSAO.get(); }
+
 		// HDR state
 		std::shared_ptr<Texture> GetHDRColorTexture() const { return m_HDRColorTexture; }
 		std::shared_ptr<Framebuffer> GetHDRFramebuffer() const { return m_HDRFramebuffer; }
...
 		std::unique_ptr<ShadowPass> m_ShadowPass;
 		std::unique_ptr<DepthNormalPrepass> m_DepthPrepass;  // Chapter 45
 		bool m_EnableDepthPrepass = false;
+		std::unique_ptr<SSAOEffect> m_SSAO;                  // Chapter 48
+		bool m_EnableSSAO = true;
 		std::unique_ptr<PostProcessPipeline> m_PostProcess;
 
 		RenderPathType m_CurrentPathType = RenderPathType::Forward;
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "DeferredRenderPath.h"
 #include "ShadowPass.h"
 #include "DepthNormalPrepass.h"
+#include "SSAOEffect.h"
 #include "PostProcessPipeline.h"
 #include "PBRMaterial.h"
 #include "LightManager.h"
...
 		// Create depth/normal prepass (Chapter 45), it shares the depth texture of the HDR framebuffer
 		m_DepthPrepass = std::make_unique<DepthNormalPrepass>(width, height, m_HDRDepthTexture);
 
+		// Create ambient occlusion (Chapter 48)
+		m_SSAO = std::make_unique<SSAOEffect>(width, height);
+
 		// Create post-processing pipeline
 		m_PostProcess = std::make_unique<PostProcessPipeline>(width, height);
 
...
 		const bool pathReady = m_ActivePath && m_ActivePath->IsValid();
 		PrepassOutput prepassOutput;
 		// A path with a G-buffer writes its own depth and normals (Chapter 47)
+		// SSAO needs depth and normals from one of the two (Chapter 48)
+		const bool useSSAO = m_EnableSSAO && m_SSAO && m_SSAO->IsValid();
 		const bool wantsPrepass = pathReady && (m_ActivePath->NeedsDepthPrepass()
-			|| (m_EnableDepthPrepass && !m_ActivePath->ProvidesGBufferDepth()));
+			|| ((m_EnableDepthPrepass || useSSAO) && !m_ActivePath->ProvidesGBufferDepth()));
 		if (wantsPrepass
 			&& m_DepthPrepass && m_DepthPrepass->IsValid())
 		{
...
 			passData.UseIBL = m_UseIBL && m_IrradianceMap && m_PrefilteredMap && m_BRDFLut;
 			passData.IBLIntensity = m_IBLIntensity;
 			passData.Lights = m_LightManager.get();
+			passData.SSAO = useSSAO ? m_SSAO.get() : nullptr;
 			passData.LowerHemisphereColor = m_LowerHemisphereColor;
 			passData.LowerHemisphereIntensity = m_LowerHemisphereIntensity;
 			std::copy(std::begin(m_ClearColor), std::end(m_ClearColor), std::begin(passData.ClearColor));
...
 		if (m_DepthPrepass)
 			m_DepthPrepass->OnResize(width, height, m_HDRDepthTexture);
 
+		// Resize ambient occlusion (Chapter 48)
+		if (m_SSAO)
+			m_SSAO->OnResize(width, height);
+
 		// Resize render path
 		if (m_ActivePath)
 			m_ActivePath->OnResize(width, height);
```

With SSAO on, the Forward path now gets a prepass even if its switch is off. If you turn SSAO off, everything runs as in Chapter 47.

---

## Step 9: Update SandboxApp

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine/Renderer/PostProcessPipeline.h>
 #include <VizEngine/Renderer/ShadowPass.h>
 #include <VizEngine/Renderer/DepthNormalPrepass.h>
+#include <VizEngine/Renderer/SSAOEffect.h>
 #include <VizEngine/Renderer/RenderPath.h>

 #include <algorithm>
...
 			const bool pathHasGBuffer = m_SceneRenderer->GetRenderPathType() == VizEngine::RenderPathType::Deferred;
 			if (pathHasGBuffer)
 				uiManager.Text("Not used: Deferred has a G-buffer");
-			if (((enablePrepass && !pathHasGBuffer) || pathNeedsPrepass) && prepass && prepass->IsValid())
+			const bool ssaoNeedsPrepass = m_SceneRenderer->GetEnableSSAO() && !pathHasGBuffer;
+			if (ssaoNeedsPrepass && !pathNeedsPrepass)
+				uiManager.Text("On: SSAO needs it");
+			if (((enablePrepass && !pathHasGBuffer) || pathNeedsPrepass || ssaoNeedsPrepass) && prepass && prepass->IsValid())
 			{
 				auto normals = prepass->GetNormalTexture();
 				float aspect = static_cast<float>(normals->GetWidth()) / static_cast<float>(normals->GetHeight());
...
 			uiManager.EndWindow();
 		}
 
+		// =========================================================================
+		// Ambient Occlusion Panel (Chapter 48)
+		// =========================================================================
+		if (m_SceneRenderer && m_SceneRenderer->GetSSAO())
+		{
+			auto* ssao = m_SceneRenderer->GetSSAO();
+			uiManager.StartWindow("SSAO");
+
+			bool enableSSAO = m_SceneRenderer->GetEnableSSAO();
+			if (uiManager.Checkbox("Enable SSAO", &enableSSAO))
+				m_SceneRenderer->SetEnableSSAO(enableSSAO);
+
+			float radius = ssao->GetRadius();
+			float bias = ssao->GetBias();
+			float power = ssao->GetPower();
+			int samples = ssao->GetSampleCount();
+			bool blur = ssao->GetEnableBlur();
+
+			if (uiManager.SliderFloat("Radius", &radius, 0.1f, 5.0f))
+				ssao->SetRadius(radius);
+			if (uiManager.SliderFloat("Bias", &bias, 0.0f, 0.2f))
+				ssao->SetBias(bias);
+			if (uiManager.SliderFloat("Power", &power, 0.5f, 4.0f))
+				ssao->SetPower(power);
+			if (uiManager.SliderInt("Samples", &samples, 1, VizEngine::SSAOEffect::MaxSamples))
+				ssao->SetSampleCount(samples);
+			if (uiManager.Checkbox("Blur", &blur))
+				ssao->SetEnableBlur(blur);
+
+			if (enableSSAO && ssao->IsValid())
+			{
+				auto occlusion = ssao->GetTexture();
+				float aspect = static_cast<float>(occlusion->GetWidth()) / static_cast<float>(occlusion->GetHeight());
+				uiManager.Image(
+					reinterpret_cast<void*>(static_cast<uintptr_t>(occlusion->GetID())),
+					320.0f, 320.0f / aspect
+				);
+				uiManager.Text("Red: open, black: occluded (one channel)");
+			}
+			uiManager.EndWindow();
+		}
+
 		// =========================================================================
 		// Render Path Panel (Chapter 46)
 		// =========================================================================
```

---

## Step 10: Update Build Files

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Renderer/MaterialFactory.cpp
     src/VizEngine/Renderer/ShadowPass.cpp
     src/VizEngine/Renderer/DepthNormalPrepass.cpp
+    src/VizEngine/Renderer/SSAOEffect.cpp
     src/VizEngine/Renderer/PostProcessPipeline.cpp
     src/VizEngine/Renderer/ForwardRenderPath.cpp
     src/VizEngine/Renderer/ForwardPlusRenderPath.cpp
...
     src/VizEngine/Renderer/RenderPath.h
     src/VizEngine/Renderer/ShadowPass.h
     src/VizEngine/Renderer/DepthNormalPrepass.h
+    src/VizEngine/Renderer/SSAOEffect.h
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

1. **Look at the SSAO panel.** The preview is red where the surface is open and dark where the cube and the pyramid stand on the ground, and in the folds of the duck. The texture has one channel, so it shows as red.
2. **Toggle Enable SSAO** and watch the ground around the cube. The change is small in the sun and clearer in the shadow, where ambient light matters more.
3. **Raise IBL Intensity** in the **IBL** panel. There is more ambient light now, so the effect is stronger.
4. **Turn Blur off.** The 4x4 pattern shows up in the preview.
5. **Move the Radius slider.** The dark areas grow and shrink.
6. **Switch the path.** The image stays the same in all three.
7. **Lower the alpha of the cube.** It disappears from the preview, and the ground below it is open again.

![Sandbox with the SSAO panel: the preview is red, with dark lines where the objects stand on the ground](../images/48-panel.png)

The preview is dark at the foot of each object and red everywhere else. To see the effect in the scene, look at the ground under the duck:

| SSAO off | SSAO on |
|---|---|
| ![The duck from behind: the ground in its shadow has the same brightness everywhere, up to the edge of the duck](../images/48-ssao-off.png) | ![The same view: the ground gets darker close to the duck, and the duck is darker at its lower edge](../images/48-ssao-on.png) |

Both pictures use an **IBL Intensity** of 1.0 instead of 0.3, so that the effect is easy to see. On the left, the duck seems to float over its shadow. On the right, it stands on the ground. There is also a soft dark line between its head and its body.

| Blur off | Blur on |
|---|---|
| ![Enlarged part of the occlusion texture at the foot of the duck: a regular pattern of dark pixels on red](../images/48-raw.png) | ![The same part after the blur: the dots are gone, and the edge of the duck is still sharp](../images/48-blurred.png) |

This is a small part of the occlusion texture, at the foot of the duck in the pictures above. It is 160x120 pixels, enlarged six times without smoothing, so every square is one pixel of the texture. For the same view, open the occlusion texture in the **Texture Viewer** of RenderDoc (**Chapter 12**) and zoom in. **Samples** is set to 4 here, because the pattern is hard to see with 16. The blur removes the dots, but the edge of the duck stays sharp.

### What does it cost?

GPU time of a whole frame, measured as in **Chapter 46**. Forward runs with the prepass in all columns:

| Path | SSAO off | 16 samples | 64 samples |
|---|---|---|---|
| Forward | 0.30 ms | 0.47 ms | 0.95 ms |
| Forward+ | 0.33 ms | 0.50 ms | 0.98 ms |
| Deferred | 0.31 ms | 0.51 ms | 0.99 ms |

The extra time is about the same for every path, and it does not depend on the scene but on the number of pixels and samples. Many engines calculate SSAO at half the resolution for this reason.

---

## Limits of the Method

- **Only what is on screen counts.** Move the camera so that an object leaves the image, and the dark area it caused disappears at the edge.
- **Hidden surfaces are unknown.** The depth buffer has one value per pixel, so it does not know how thick an object is.
- **Reflections are darkened too.** Our `ao` factor covers the whole ambient term, including the mirror-like part. That is a simplification: a smooth metal reflects from one direction, not from the whole hemisphere.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Everything is dark | The hemisphere points into the surface, or the comparison is reversed | Rotate the normal to view space; remember that closer means a larger `z` |
| AO changes when the camera turns | World-space normals used with view-space positions | Multiply the normal with `mat3(u_View)` |
| Dark outlines around objects far in front of others | No range check | Use the `smoothstep` over `u_Radius / distance` |
| A fine pattern on all dark areas | Blur off, or its width does not match the pattern | Average exactly four pixels in each direction |
| Dark corners painted on glass | AO applied to transparent objects | Set `u_UseSSAO` to false in `ExecuteTransparent()` |
| Sunlit areas get darker | AO multiplied over the finished image | Apply it to the ambient term only |
| No AO on the Forward path | No prepass ran, so there are no normals | Let `SceneRenderer` request the prepass when SSAO is on |

---

## Milestone

**Chapter 48 Complete — SSAO**

At this point, your engine has:

**Ambient occlusion between objects**, calculated from depth and normals alone.

**A bilateral blur** that removes noise and keeps edges.

**A screen-space effect that works in all three paths**, because each one runs it at the moment its depth and normals are ready.

---

## Exercises

1. **Occlusion for mirrors.** In `pbr_lighting.glsl`, `ao` darkens `specularIBL` as much as the diffuse part. Use it for the diffuse part only, and then try something in between: the smoother the surface, the weaker the effect. *Check:* smooth metal loses its dark areas completely. The ground keeps most of them, but gets a little lighter as well. Decide which picture you believe, and why.
2. **Half the size.** Let `SSAOEffect` work with half the width and half the height. A pixel of the small image is no longer a pixel of the depth buffer, so every `texelFetch()` with `gl_FragCoord` needs a second look, in the two SSAO shaders, in `pbr_lighting.glsl` and in `instanced.shader`. *Check:* the dark areas stay at the same places, also with the instancing demo on. Look at the edges of objects: what got worse?

---

## What's Next

SSAO asks the depth buffer whether a point is hidden. We can ask it more: follow a ray across the screen until it hits something, and show what is there.

**Chapter 49: Screen-Space Reflections** does this for the reflected view direction. A shiny floor will then reflect the objects standing on it, and not only the sky.

> **Next:** [Chapter 49: Screen-Space Reflections](49_ScreenSpaceReflections.md)

> **Previous:** [Chapter 47: Deferred Rendering](47_DeferredRendering.md)

> **Index:** [Table of Contents](INDEX.md)
