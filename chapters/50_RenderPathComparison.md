\newpage

# Chapter 50: Render Path Comparison

The engine has three render paths that draw almost the same picture. In this chapter, two of them share one window, and a GPU timer shows what each pass costs. At the end we choose a default path, with numbers as the reason.

---

## Introduction

**Chapters 46** and **47** promised speed: Forward+ and Deferred are made for many lights. **Chapters 48** and **49** added two effects that run in every path. Which path should you use, and what do the effects cost? The Sandbox cannot tell you.

It shows a frame rate, but that number does not help much. With VSync on, it is the refresh rate of your display. With VSync off, it is one number for everything: the shadow map, the lighting, the user interface and the CPU. It can tell you that a frame is slow, but not why.

The pictures do not help either. Switch the path in the **Render Path** panel, and nothing seems to happen. That is a success, but you have to believe it, because you never see two paths at the same time.

**This chapter's solution** has two parts:

- **A GPU timer.** The GPU writes down its clock before and after each pass.
- **A comparison.** The left part of the window comes from one path, the right part from another. You can move the seam between them. Each side can also switch SSAO and SSR on or off.

On the way, we tidy up the user interface. There is one window for each feature now, and at the first start they all lie on top of each other.

---

## What We're Building

| Class / File | Description |
|---|---|
| **GPUTimer** | Measures passes on the GPU without waiting for it. |
| **RenderPassData**, all three paths, **PostProcessPipeline** update | Name their passes for the timer. |
| **Renderer** update | The scissor test, which limits drawing to a rectangle. |
| **SceneRenderer** update | Draws a frame once per side, each with its own path, effects and timer. |
| **UIManager** update | Sections, an overlay, and a place for each window at the first start. |
| **SandboxApp** update | One settings window, one window for debug views, a table of GPU times. |

---

## Background

### The CPU and the GPU do not work at the same time

In **Chapter 38**, we measured the creation of the IBL maps with `std::chrono`. Can we measure a pass the same way?

```cpp
auto start = std::chrono::steady_clock::now();
m_ShadowPass->Process(/* ... */);
auto end = std::chrono::steady_clock::now();  // What did we measure?
```

A draw call only puts a command into a queue. The GPU executes it later, often when the CPU is already busy with the next frame. This code measures how long the CPU needs to write the commands, not how long the GPU needs to draw.

We could call `glFinish()`, which waits until the queue is empty. But then CPU and GPU never work at the same time, and we would slow down the program that we want to measure.

### Timestamps

The GPU has a clock of its own. A **timestamp query** is one more command in the queue: "when you have finished everything before this point, write down the time." We put one before a pass and one after it:

$$t_{pass} = t_{end} - t_{begin}$$

The result comes later, because the GPU is behind the CPU. So we never ask for the time of this frame. We keep the queries of the last few frames in a queue, and take the results when they are there. On our test machine, they were up to three frames late. For a number on the screen, that does not matter.

OpenGL also has `GL_TIME_ELAPSED`, which measures the time between two commands with one query. But only one such query can run at a time. We will need two timers that run at once, and with timestamps that is no problem.

### Two paths, one framebuffer

For the comparison, we draw the whole frame twice, once per side, and show a part of each. Do we need two of everything?

Only for things that must survive until the next frame, or that differ between the sides. The HDR framebuffer, the prepass and SSAO are finished with one side before the other side starts, so both can use the same ones. `SSREffect` is different: it keeps the color of the last frame. With only one, each side would reflect the picture of the other. The shadow map depends only on the light, so it is drawn once for both.

```mermaid
flowchart TD
    A[Shadow map] --> B[Side B: prepass, path, bloom]
    B --> C[Tone mapping, right of the seam]
    C --> D[Side A: prepass, path, bloom]
    D --> E[Tone mapping, left of the seam]
```

Each side is drawn in full size, and only the last pass is cut. This has two reasons. Screen-space effects read the whole picture, so SSR at the seam must know what is on the other side of it. And the times stay those of a real frame: with half a picture, most passes would cost less.

### The scissor test

The **scissor test** is a rectangle in window coordinates. Pixels outside of it do not change. We draw the tone mapping quad over the whole window as always, and let the scissor test keep one part of it.

Unlike the viewport, the scissor rectangle does not move or scale the picture. It also applies to `glClear()`, and to every framebuffer until we switch it off.

---

## Step 1: GPUTimer

**Create `VizEngine/src/VizEngine/OpenGL/GPUTimer.h`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/GPUTimer.h
// Chapter 50: Render Path Comparison — measures how long the GPU needs for each pass.

#pragma once

#include "VizEngine/Core.h"
#include <chrono>
#include <deque>
#include <string>
#include <vector>

namespace VizEngine
{
	/**
	 * GPUTimer measures passes with timestamp queries.
	 *
	 * The GPU works on a frame after the CPU has sent it, so the times of a frame arrive a few
	 * frames later. EndFrame() takes what is ready and never waits for the rest.
	 *
	 * Usage:
	 *   { GPUTimer::Scope scope(timer, "Shadow"); ... }  // for each pass
	 *   timer->EndFrame();                               // once per frame
	 *   timer->GetMilliseconds("Shadow");
	 */
	class VizEngine_API GPUTimer
	{
	public:
		GPUTimer() = default;
		~GPUTimer();

		// Prevent copying, the queries have one owner
		GPUTimer(const GPUTimer&) = delete;
		GPUTimer& operator=(const GPUTimer&) = delete;

		/**
		 * Measures from its construction to the end of the block. Does nothing without a timer.
		 */
		class Scope
		{
		public:
			Scope(GPUTimer* timer, const char* name) : m_Timer(timer) { if (m_Timer) m_Timer->Begin(name); }
			~Scope() { if (m_Timer) m_Timer->End(); }

			Scope(const Scope&) = delete;
			Scope& operator=(const Scope&) = delete;

		private:
			GPUTimer* m_Timer;
		};

		/**
		 * Start a pass. Passes cannot be nested. Two passes with the same name are added up.
		 */
		void Begin(const char* name);
		void End();

		/**
		 * Call this once per frame, after the last pass.
		 */
		void EndFrame();

		/**
		 * Average time per frame over the last half second. 0 for a pass that did not run.
		 */
		float GetMilliseconds(const std::string& name) const;

		/**
		 * The sum of all passes.
		 */
		float GetTotalMilliseconds() const;

	private:
		struct Pass
		{
			std::string Name;
			unsigned int BeginQuery = 0;
			unsigned int EndQuery = 0;
		};

		struct Time
		{
			std::string Name;
			double Milliseconds = 0.0;
		};

		unsigned int WriteTimestamp();
		double ReadTimestamp(unsigned int query);
		void AddTime(const std::string& name, double milliseconds);

		std::vector<Pass> m_CurrentFrame;
		std::deque<std::vector<Pass>> m_WaitingFrames;  // Sent to the GPU, oldest first

		std::vector<unsigned int> m_Queries;      // All of them, for the destructor
		std::vector<unsigned int> m_FreeQueries;  // Already read, so they can be used again

		std::vector<Time> m_Sums;      // Since m_AverageStart
		std::vector<Time> m_Averages;  // Of the last finished half second
		int m_FrameCount = 0;
		std::chrono::steady_clock::time_point m_AverageStart = std::chrono::steady_clock::now();
	};
}
```

`Scope` uses the pattern that you know from our OpenGL classes: the constructor starts something and the destructor ends it. A pass is measured until the end of its block, even if it returns early. We do not have to remember `End()`.

**Create `VizEngine/src/VizEngine/OpenGL/GPUTimer.cpp`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/GPUTimer.cpp

#include "GPUTimer.h"

#include <glad/glad.h>

namespace VizEngine
{
	GPUTimer::~GPUTimer()
	{
		if (!m_Queries.empty())
			glDeleteQueries(static_cast<GLsizei>(m_Queries.size()), m_Queries.data());
	}

	void GPUTimer::Begin(const char* name)
	{
		m_CurrentFrame.push_back({ name, WriteTimestamp(), 0 });
	}

	void GPUTimer::End()
	{
		m_CurrentFrame.back().EndQuery = WriteTimestamp();
	}

	unsigned int GPUTimer::WriteTimestamp()
	{
		if (m_FreeQueries.empty())
		{
			unsigned int query = 0;
			glGenQueries(1, &query);
			m_Queries.push_back(query);
			m_FreeQueries.push_back(query);
		}

		const unsigned int query = m_FreeQueries.back();
		m_FreeQueries.pop_back();

		// The GPU writes its clock into the query when it has finished everything before this command
		glQueryCounter(query, GL_TIMESTAMP);
		return query;
	}

	double GPUTimer::ReadTimestamp(unsigned int query)
	{
		GLuint64 nanoseconds = 0;
		glGetQueryObjectui64v(query, GL_QUERY_RESULT, &nanoseconds);
		m_FreeQueries.push_back(query);
		return static_cast<double>(nanoseconds) / 1.0e6;
	}

	void GPUTimer::EndFrame()
	{
		if (!m_CurrentFrame.empty())
			m_WaitingFrames.push_back(std::move(m_CurrentFrame));
		m_CurrentFrame.clear();

		while (!m_WaitingFrames.empty())
		{
			// When the last timestamp of a frame is there, so are the ones before it.
			// Reading a result that is not ready would stop the CPU until the GPU has caught up
			int ready = 0;
			glGetQueryObjectiv(m_WaitingFrames.front().back().EndQuery, GL_QUERY_RESULT_AVAILABLE, &ready);
			if (!ready) break;

			for (const Pass& pass : m_WaitingFrames.front())
			{
				const double begin = ReadTimestamp(pass.BeginQuery);
				const double end = ReadTimestamp(pass.EndQuery);
				AddTime(pass.Name, end - begin);
			}
			m_WaitingFrames.pop_front();
			m_FrameCount++;
		}

		// Single frames vary too much to read, so show an average
		const auto now = std::chrono::steady_clock::now();
		if (m_FrameCount > 0 && now - m_AverageStart >= std::chrono::milliseconds(500))
		{
			for (Time& time : m_Sums)
				time.Milliseconds /= m_FrameCount;

			m_Averages = std::move(m_Sums);
			m_Sums.clear();
			m_FrameCount = 0;
			m_AverageStart = now;
		}
	}

	void GPUTimer::AddTime(const std::string& name, double milliseconds)
	{
		for (Time& time : m_Sums)
		{
			if (time.Name == name)
			{
				time.Milliseconds += milliseconds;
				return;
			}
		}
		m_Sums.push_back({ name, milliseconds });
	}

	float GPUTimer::GetMilliseconds(const std::string& name) const
	{
		for (const Time& time : m_Averages)
		{
			if (time.Name == name)
				return static_cast<float>(time.Milliseconds);
		}
		return 0.0f;
	}

	float GPUTimer::GetTotalMilliseconds() const
	{
		double total = 0.0;
		for (const Time& time : m_Averages)
			total += time.Milliseconds;
		return static_cast<float>(total);
	}
}
```

**`glQueryCounter()`** puts the command into the queue. It returns at once.

**`GL_QUERY_RESULT_AVAILABLE`** is the important line. `GL_QUERY_RESULT` always gives an answer, but if the GPU is not there yet, the CPU stops and waits. So we first ask whether the result is ready. If it is not, we try again in the next frame.

**The free list.** When a query has been read, the next frame uses it again. After a few frames, the timer has all the queries it will ever need.

**The average.** The times of single frames jump up and down, and nobody can read a number that changes with every frame. We add up all frames of half a second and divide by their number.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/OpenGL/glad.c
     src/VizEngine/OpenGL/FullscreenQuad.cpp
     src/VizEngine/OpenGL/Texture3D.cpp
     src/VizEngine/OpenGL/ShaderStorageBuffer.cpp
+    src/VizEngine/OpenGL/GPUTimer.cpp
     # Renderer
     src/VizEngine/Renderer/Skybox.cpp
     src/VizEngine/OpenGL/Framebuffer.cpp
     src/VizEngine/OpenGL/CubemapUtils.cpp
...
     include/KHR/khrplatform.h
     src/VizEngine/OpenGL/FullscreenQuad.h
     src/VizEngine/OpenGL/Texture3D.h
     src/VizEngine/OpenGL/Commons.h
     src/VizEngine/OpenGL/ShaderStorageBuffer.h
+    src/VizEngine/OpenGL/GPUTimer.h
     # Renderer headers
     src/VizEngine/Renderer/Skybox.h
     src/VizEngine/OpenGL/Framebuffer.h
     src/VizEngine/OpenGL/CubemapUtils.h
```

---

## Step 2: Name the Passes

`SceneRenderer` can measure the passes that it starts itself. But SSAO, SSR and light culling run inside a path. So the paths get the timer too.

**Update `VizEngine/src/VizEngine/Renderer/RenderPassData.h`:**

```diff
 // Chapter 47: The textures of the target framebuffer, for paths that build framebuffers of their own.
 // Chapter 48: SSAO, which each path runs as soon as it has depth and normals.
 // Chapter 49: SSR, at the same moment.
+// Chapter 50: A timer, so that the paths can measure their passes.
 
 #pragma once
 
...
 	class LightManager;
 	class SSAOEffect;
 	class SSREffect;
+	class GPUTimer;
 
 	/**
 	 * Output from the shadow mapping pass.
...
 		// Screen-space reflections (Chapter 49). Null when they are switched off
 		SSREffect* SSR = nullptr;
 
+		// Measures the passes (Chapter 50). May be null
+		GPUTimer* Timer = nullptr;
+
 		// Lower hemisphere fallback
 		glm::vec3 LowerHemisphereColor = glm::vec3(0.15f, 0.15f, 0.2f);
 		float LowerHemisphereIntensity = 0.5f;
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff
 #include "SSAOEffect.h"
 #include "SSREffect.h"
 #include "VizEngine/OpenGL/Commons.h"
+#include "VizEngine/OpenGL/GPUTimer.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Shader.h"
 #include "VizEngine/OpenGL/Texture.h"
...
 		const std::shared_ptr<Texture> normals = hasPrepass ? data.Prepass->NormalTexture : nullptr;
 		ComputeAmbientOcclusion(data, depth, normals);
 		ComputeReflections(data, depth, normals);
+
+		GPUTimer::Scope scope(data.Timer, "Lighting");  // Chapter 50
 
 		// Bind HDR framebuffer
 		data.TargetFramebuffer->Bind();
...
 		const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals)
 	{
 		m_AmbientOcclusion = nullptr;
-		if (data.SSAO && data.Quad && depth && normals)
-			m_AmbientOcclusion = data.SSAO->Process(*data.CameraPtr, *data.RendererPtr, *data.Quad, depth, normals);
+		if (!data.SSAO || !data.Quad || !depth || !normals) return;
+
+		GPUTimer::Scope scope(data.Timer, "SSAO");
+		m_AmbientOcclusion = data.SSAO->Process(*data.CameraPtr, *data.RendererPtr, *data.Quad, depth, normals);
 	}
 
 	void ForwardRenderPath::ComputeReflections(const RenderPassData& data,
 		const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals)
 	{
 		m_Reflections = nullptr;
-		if (data.SSR && data.Quad && depth && normals)
-			m_Reflections = data.SSR->Process(*data.CameraPtr, *data.RendererPtr, *data.Quad, depth, normals);
+		if (!data.SSR || !data.Quad || !depth || !normals) return;
+
+		GPUTimer::Scope scope(data.Timer, "SSR");
+		m_Reflections = data.SSR->Process(*data.CameraPtr, *data.RendererPtr, *data.Quad, depth, normals);
 	}
 
 	void ForwardRenderPath::UploadAmbientOcclusion(Shader& shader)
```

The scope in `Execute()` starts after SSAO and SSR, because those two have scopes of their own. Our passes follow each other and are never nested. That way, their sum is the time of the frame.

The conditions in both `Compute` functions are turned around: they return early now. A pass that does not run then takes no timestamps at all.

**Update `VizEngine/src/VizEngine/Renderer/ForwardPlusRenderPath.cpp`:**

```diff
 #include "LightManager.h"
 #include "PBRMaterial.h"
 #include "VizEngine/OpenGL/Commons.h"
+#include "VizEngine/OpenGL/GPUTimer.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Shader.h"
 #include "VizEngine/OpenGL/ShaderStorageBuffer.h"
...
 	{
 		if (!data.Lights || !depthTexture) return false;
 
+		GPUTimer::Scope scope(data.Timer, "Light culling");  // Chapter 50
+
 		const int lightCount = data.Lights->GetPointLightCount();
 		const int tileCountY = (m_Height + TileSize - 1) / TileSize;
 		m_TileCountX = (m_Width + TileSize - 1) / TileSize;
...
 
 	void ForwardPlusRenderPath::OnImGuiDebug()
 	{
-		ImGui::Begin("Forward+");
 		ImGui::Text("Tiles: %d x %d", m_TileCountX, (m_Height + TileSize - 1) / TileSize);
 		ImGui::Text("Tile lists: %.1f KB", m_TransparentOffset * 2 * sizeof(unsigned int) / 1024.0f);
 		ImGui::Checkbox("Light Heatmap", &m_ShowHeatmap);
 		if (m_ShowHeatmap)
 			ImGui::Text("Blue: 1 light, green: 16, red: 32 or more");
-		ImGui::End();
 	}
 }
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff
 #include "VizEngine/OpenGL/Commons.h"
 #include "VizEngine/OpenGL/Framebuffer.h"
 #include "VizEngine/OpenGL/FullscreenQuad.h"
+#include "VizEngine/OpenGL/GPUTimer.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Shader.h"
 #include "VizEngine/OpenGL/Texture.h"
...
 		ComputeAmbientOcclusion(data, m_DepthTexture, m_NormalTexture);  // Chapter 48
 		ComputeReflections(data, m_DepthTexture, m_NormalTexture);       // Chapter 49
 		m_LightsCulled = CullLights(data, m_DepthTexture);
+		GPUTimer::Scope scope(data.Timer, "Lighting");  // Chapter 50
 		LightingPass(data);
 
 		// From here on everything is drawn forward, on top of the lit image.
...
 		auto& scene = *data.ScenePtr;
 		auto& renderer = *data.RendererPtr;
 		auto& shader = *m_GeometryShader;
+		GPUTimer::Scope scope(data.Timer, "G-buffer");  // Chapter 50
 
 		m_GBuffer->Bind();
 
...
 		ForwardPlusRenderPath::OnImGuiDebug();
 		if (!m_GBuffer) return;
 
-		ImGui::Begin("G-Buffer");
 		const float width = 320.0f;
 		const float height = width * m_GBuffer->GetHeight() / m_GBuffer->GetWidth();
 		auto show = [&](const char* label, const Texture& texture)
...
 		show("World normals", *m_NormalTexture);
 		show("Roughness (red), AO (green), metallic (blue)", *m_MaterialTexture);
 		show("Emissive", *m_EmissiveTexture);
-		ImGui::End();
 	}
 }
```

In the deferred path, "Lighting" also contains the instanced objects, which are drawn forward after the lighting pass. In the forward paths, they are part of "Lighting" as well, so the numbers can be compared.

Both files lose their `ImGui::Begin()` and `ImGui::End()`. With two paths in one frame, both would write into a window called "Forward+", and nobody could tell which line belongs to which path. From now on, the caller opens the window. Note this in the headers.

**Update `VizEngine/src/VizEngine/Renderer/RenderPath.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/RenderPath.h
 // Chapter 43: Abstract base class for rendering strategies.
 // Chapter 46: A type for each path, the request for a prepass, and a debug UI.
 // Chapter 47: A path can bring its own depth.
+// Chapter 50: OnImGuiDebug() draws into the window of the caller.
 
 #pragma once
 
...
 		virtual void OnResize(int width, int height) = 0;
 
 		/**
-		 * Render path-specific debug UI (e.g., G-buffer visualization, tile heatmap).
+		 * Render path-specific debug UI (e.g., G-buffer visualization, tile heatmap)
+		 * into the current ImGui window (Chapter 50).
 		 */
 		virtual void OnImGuiDebug() {}
 
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardPlusRenderPath.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/ForwardPlusRenderPath.h
 // Chapter 46: Forward rendering with tile-based light culling in a compute shader.
 // Chapter 47: Culling takes any depth texture, so the deferred path can use it too.
+// Chapter 50: The debug UI draws into the window of the caller.
 
 #pragma once
 
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.h`:**

```diff
 // Chapter 47: Deferred rendering. Materials go into a G-buffer, lighting happens in screen space.
 // Chapter 48: SSAO between the geometry pass and the lighting pass.
 // Chapter 49: SSR at the same place.
+// Chapter 50: The debug UI draws into the window of the caller.
 
 #pragma once
 
```

---

## Step 3: Write to a Part of the Window

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/Renderer.h
 // Chapter 45: Depth & Normal Prepass — ClearColor added.
 // Chapter 46: Forward+ Rendering — Dispatch and IssueMemoryBarrier added.
+// Chapter 50: Render Path Comparison — scissor test added.
 
 #pragma once
 
...
         // (Not "MemoryBarrier": the Windows headers define a macro of that name)
         void IssueMemoryBarrier(unsigned int barriers) const;
 
+        // =====================================================================
+        // Chapter 50: Scissor Test
+        // =====================================================================
+
+        // Only pixels inside the rectangle change. Holds for every framebuffer, and for clears too
+        void EnableScissorTest(int x, int y, int width, int height);
+        void DisableScissorTest();
+
     private:
         std::vector<std::array<int, 4>> m_ViewportStack;
     };
```

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.cpp`:**

```diff
         glMemoryBarrier(barriers);
     }
 
+    // =========================================================================
+    // Chapter 50: Scissor Test
+    // =========================================================================
+
+    void Renderer::EnableScissorTest(int x, int y, int width, int height)
+    {
+        glEnable(GL_SCISSOR_TEST);
+        glScissor(x, y, width, height);
+    }
+
+    void Renderer::DisableScissorTest()
+    {
+        glDisable(GL_SCISSOR_TEST);
+    }
+
 }  // namespace VizEngine
```

**Update `VizEngine/src/VizEngine/Renderer/PostProcessPipeline.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/PostProcessPipeline.h
 // Chapter 43: Composes Bloom + Tone Mapping + Color Grading (extracted from SandboxApp).
+// Chapter 50: Can write to a part of the window only, and measures its passes.
 
 #pragma once
 
...
 	class Bloom;
 	class FullscreenQuad;
 	class Renderer;
+	class GPUTimer;
+
+	/**
+	 * A part of the window, from its bottom to its top (Chapter 50).
+	 */
+	struct ScreenRegion
+	{
+		int X = 0;
+		int Width = 0;
+	};
 
 	/**
 	 * Post-processing pipeline: Bloom -> Tone Mapping -> Color Grading.
...
 		 * @param renderer The renderer for state management
 		 * @param windowWidth Window width for viewport
 		 * @param windowHeight Window height for viewport
+		 * @param region The part of the window to write, or null for all of it (Chapter 50)
+		 * @param timer Measures bloom and tone mapping, may be null (Chapter 50)
 		 */
 		void Process(std::shared_ptr<Texture> hdrColorTexture, Renderer& renderer,
-		             int windowWidth, int windowHeight);
+		             int windowWidth, int windowHeight,
+		             const ScreenRegion* region = nullptr, GPUTimer* timer = nullptr);
 
 		/**
 		 * Recreate internal resources on resize.
```

Both new parameters have a default, so a call without them still works.

**Update `VizEngine/src/VizEngine/Renderer/PostProcessPipeline.cpp`:**

```diff
 #include "VizEngine/OpenGL/FullscreenQuad.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Commons.h"
+#include "VizEngine/OpenGL/GPUTimer.h"
 #include "VizEngine/Log.h"
 
 #include <glad/glad.h>
...
 
 	void PostProcessPipeline::Process(std::shared_ptr<Texture> hdrColorTexture,
 	                                  Renderer& renderer,
-	                                  int windowWidth, int windowHeight)
+	                                  int windowWidth, int windowHeight,
+	                                  const ScreenRegion* region, GPUTimer* timer)
 	{
 		if (!m_IsValid || !hdrColorTexture) return;
 
...
 			m_Bloom->SetKnee(m_BloomKnee);
 			m_Bloom->SetBlurPasses(m_BloomBlurPasses);
 
+			GPUTimer::Scope scope(timer, "Bloom");  // Chapter 50
 			bloomTexture = m_Bloom->Process(hdrColorTexture);
 		}
 
 		// Pass 2: Tone mapping + compositing to screen
+		GPUTimer::Scope scope(timer, "Tone mapping");  // Chapter 50
+
+		// Not earlier: the scissor test would also cut the framebuffers of the bloom
+		if (region)
+			renderer.EnableScissorTest(region->X, 0, region->Width, windowHeight);
+
 		renderer.SetViewport(0, 0, windowWidth, windowHeight);
 		float clearColor[4] = { 0.0f, 0.0f, 0.0f, 1.0f };
 		renderer.Clear(clearColor);
...
 
 		m_FullscreenQuad->Render();
 
+		if (region)
+			renderer.DisableScissorTest();
+
 		renderer.EnableDepthTest();
 	}
 
```

**Where the scissor test starts matters.** The bloom draws into framebuffers of half the size. With a scissor rectangle that was made for the window, it would lose a part of its picture. So we switch the test on after the bloom, and off as soon as the quad is drawn.

`renderer.Clear()` comes after the scissor test starts. It clears only our part of the window, and the other side keeps its picture.

---

## Step 4: Two Sides in SceneRenderer

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 45: Optional depth/normal prepass before the main render path.
 // Chapter 46: The render path can be changed while the program runs.
 // Chapter 48: Owns the SSAO effect. The render paths run it when their depth and normals are ready.
 // Chapter 49: Owns the SSR effect too, and stores the lit scene for its next frame.
+// Chapter 50: Can draw two render paths next to each other, and measures the passes of both.
 
 #pragma once
 
...
 	class SSREffect;
 	class PostProcessPipeline;
 	class LightManager;
+	class GPUTimer;
+	struct ScreenRegion;
 	class Scene;
 	class Camera;
 	class Renderer;
...
 		bool GetEnableSSR() const { return m_EnableSSR; }
 		SSREffect* GetSSR() { return m_SSR.get(); }
 
+		// =====================================================================
+		// Comparison (Chapter 50): one picture, side A left of the seam and side B right of it.
+		// Everything above controls side A. Side B has its own path and its own switches for SSAO and SSR,
+		// and shares all other settings. The whole frame is drawn once per side
+		// =====================================================================
+
+		void SetEnableComparison(bool enable);
+		bool GetEnableComparison() const { return m_ComparePath != nullptr; }
+
+		void SetComparePath(RenderPathType type);
+		RenderPathType GetComparePathType() const { return m_ComparePathType; }
+		const char* GetComparePathName() const;
+
+		void SetCompareSSAO(bool enable) { m_CompareEnableSSAO = enable; }
+		void SetCompareSSR(bool enable) { m_CompareEnableSSR = enable; }
+		bool GetCompareSSAO() const { return m_CompareEnableSSAO; }
+		bool GetCompareSSR() const { return m_CompareEnableSSR; }
+
+		// 0 is the left edge of the window, 1 the right one
+		void SetSeam(float seam) { m_Seam = glm::clamp(seam, 0.0f, 1.0f); }
+		float GetSeam() const { return m_Seam; }
+
+		// GPU times of each side. Side B has none while the comparison is off
+		const GPUTimer* GetTimer() const { return m_Timer.get(); }
+		const GPUTimer* GetCompareTimer() const { return m_CompareTimer.get(); }
+
 		// HDR state
 		std::shared_ptr<Texture> GetHDRColorTexture() const { return m_HDRColorTexture; }
 		std::shared_ptr<Framebuffer> GetHDRFramebuffer() const { return m_HDRFramebuffer; }
...
 
 	private:
 		void CreateHDRFramebuffer(int width, int height);
+
+		/**
+		 * What differs between the two sides of a comparison (Chapter 50).
+		 */
+		struct Side
+		{
+			RenderPath* Path = nullptr;
+			SSREffect* SSR = nullptr;
+			bool EnableSSAO = true;
+			bool EnableSSR = true;
+			GPUTimer* Timer = nullptr;
+			const ScreenRegion* Region = nullptr;  // Null for the whole window
+		};
+
+		/**
+		 * Everything in a frame after the shadow pass, for one side.
+		 */
+		void RenderSide(const Side& side, Scene& scene, Camera& camera, Renderer& renderer, const ShadowData& shadowData);
+
+		/**
+		 * Create a path that works. Changes the type to Forward if the wanted path does not load.
+		 */
+		std::unique_ptr<RenderPath> CreatePath(RenderPathType& type) const;
 
 		void RenderStencilOutline(Scene& scene, Camera& camera, Renderer& renderer);
 
...
 		std::unique_ptr<PostProcessPipeline> m_PostProcess;
 
 		RenderPathType m_CurrentPathType = RenderPathType::Forward;
+		std::unique_ptr<GPUTimer> m_Timer;                             // Chapter 50
+
+		// Side B of the comparison (Chapter 50). The pointers are null while it is off
+		std::unique_ptr<RenderPath> m_ComparePath;
+		std::unique_ptr<SSREffect> m_CompareSSR;  // Its own, because it keeps the last frame
+		std::unique_ptr<GPUTimer> m_CompareTimer;
+		RenderPathType m_ComparePathType = RenderPathType::Forward;
+		bool m_CompareEnableSSAO = true;
+		bool m_CompareEnableSSR = true;
+		float m_Seam = 0.5f;
 
 		// HDR framebuffer (shared across all paths)
 		std::shared_ptr<Framebuffer> m_HDRFramebuffer;
```

`Side` is a small bundle of pointers. It says what is different between the two halves of a comparison, and everything that it does not name is shared.

The existing functions such as `SetRenderPath()` and `SetEnableSSR()` keep their meaning and control side A. A program that never compares anything does not notice the change.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "VizEngine/OpenGL/Texture.h"
 #include "VizEngine/OpenGL/Framebuffer.h"
 #include "VizEngine/OpenGL/FullscreenQuad.h"
+#include "VizEngine/OpenGL/GPUTimer.h"
 #include "VizEngine/Core/Scene.h"
 #include "VizEngine/Core/SceneObject.h"
 #include "VizEngine/Core/Camera.h"
...
 #include "VizEngine/Renderer/Skybox.h"
 #include "VizEngine/Log.h"
 
+#include "imgui.h"
 #include <glad/glad.h>
+#include <algorithm>
 
 namespace VizEngine
 {
...
 		// Create light manager (Chapter 44)
 		m_LightManager = std::make_unique<LightManager>();
 
-		// Default to forward rendering
-		m_ActivePath = std::make_unique<ForwardRenderPath>();
-		m_ActivePath->OnAttach(width, height);
+		// Create GPU timer (Chapter 50)
+		m_Timer = std::make_unique<GPUTimer>();
+
+		// Create the default render path
+		m_ActivePath = CreatePath(m_CurrentPathType);
 
 		VP_CORE_INFO("SceneRenderer created: {}x{}, path={}", width, height, m_ActivePath->GetName());
 	}
...
 	{
 		if (m_ActivePath)
 			m_ActivePath->OnDetach();
+		if (m_ComparePath)
+			m_ComparePath->OnDetach();
 	}
 
 	void SceneRenderer::Render(Scene& scene, Camera& camera, Renderer& renderer)
```

The constructor used to create the forward path itself. Now `CreatePath()` does that, which you will add below.

`Render()` is cut in two. The first part runs once per frame and ends with the shadow map. The rest becomes `RenderSide()`:

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		ShadowData shadowData;
 		if (m_ShadowPass && m_ShadowPass->IsValid() && m_LightManager->HasDirectionalLight())
 		{
+			// Both sides use this shadow map, so it counts for both (Chapter 50)
+			GPUTimer::Scope scope(m_Timer.get(), "Shadow");
+			GPUTimer::Scope compareScope(m_CompareTimer.get(), "Shadow");
 			shadowData = m_ShadowPass->Process(scene, m_LightManager->GetDirectionalLight(), renderer, drawInstanced);
 		}
 
 		// =====================================================================
+		// The rest of the frame, once per side (Chapter 50)
+		// =====================================================================
+		Side side;
+		side.Path = m_ActivePath.get();
+		side.SSR = m_SSR.get();
+		side.EnableSSAO = m_EnableSSAO;
+		side.EnableSSR = m_EnableSSR;
+		side.Timer = m_Timer.get();
+
+		ScreenRegion left, right;
+		if (m_ComparePath)
+		{
+			// The sides leave two pixels between them. What we clear here shows as a black line
+			const float black[4] = { 0.0f, 0.0f, 0.0f, 1.0f };
+			m_HDRFramebuffer->Unbind();
+			renderer.ClearColor(black);
+
+			const int seam = static_cast<int>(m_Seam * m_Width);
+			left = { 0, std::max(seam - 1, 0) };
+			right = { seam + 1, std::max(m_Width - seam - 1, 0) };
+			side.Region = &left;
+
+			m_CompareSSR->SetStepCount(m_SSR->GetStepCount());
+			m_CompareSSR->SetMaxDistance(m_SSR->GetMaxDistance());
+			m_CompareSSR->SetThickness(m_SSR->GetThickness());
+
+			Side compareSide;
+			compareSide.Path = m_ComparePath.get();
+			compareSide.SSR = m_CompareSSR.get();
+			compareSide.EnableSSAO = m_CompareEnableSSAO;
+			compareSide.EnableSSR = m_CompareEnableSSR;
+			compareSide.Timer = m_CompareTimer.get();
+			compareSide.Region = &right;
+
+			// Side B first: the sides share their framebuffers, and debug views should show side A
+			RenderSide(compareSide, scene, camera, renderer, shadowData);
+			m_CompareTimer->EndFrame();
+		}
+
+		RenderSide(side, scene, camera, renderer, shadowData);
+		m_Timer->EndFrame();
+	}
+
+	void SceneRenderer::RenderSide(const Side& side, Scene& scene, Camera& camera, Renderer& renderer, const ShadowData& shadowData)
+	{
+		const bool drawInstanced = m_InstancedShader != nullptr;
+
+		// =====================================================================
 		// 2. Depth/Normal Prepass (Chapter 45)
 		// =====================================================================
-		const bool pathReady = m_ActivePath && m_ActivePath->IsValid();
+		const bool pathReady = side.Path && side.Path->IsValid();
 		PrepassOutput prepassOutput;
 		// A path with a G-buffer writes its own depth and normals (Chapter 47)
 		// SSAO and SSR need depth and normals from one of the two (Chapters 48, 49)
-		const bool useSSAO = m_EnableSSAO && m_SSAO && m_SSAO->IsValid();
+		const bool useSSAO = side.EnableSSAO && m_SSAO && m_SSAO->IsValid();
 		const bool useIBL = m_UseIBL && m_IrradianceMap && m_PrefilteredMap && m_BRDFLut;
-		const bool useSSR = m_EnableSSR && useIBL && m_SSR && m_SSR->IsValid();
-		const bool wantsPrepass = pathReady && (m_ActivePath->NeedsDepthPrepass()
-			|| ((m_EnableDepthPrepass || useSSAO || useSSR) && !m_ActivePath->ProvidesGBufferDepth()));
+		const bool useSSR = side.EnableSSR && useIBL && side.SSR && side.SSR->IsValid();
+		const bool wantsPrepass = pathReady && (side.Path->NeedsDepthPrepass()
+			|| ((m_EnableDepthPrepass || useSSAO || useSSR) && !side.Path->ProvidesGBufferDepth()));
 		if (wantsPrepass
 			&& m_DepthPrepass && m_DepthPrepass->IsValid())
 		{
+			GPUTimer::Scope scope(side.Timer, "Prepass");
 			prepassOutput = m_DepthPrepass->Process(scene, camera, renderer, drawInstanced);
 		}
 
...
 			passData.IBLIntensity = m_IBLIntensity;
 			passData.Lights = m_LightManager.get();
 			passData.SSAO = useSSAO ? m_SSAO.get() : nullptr;
-			passData.SSR = useSSR ? m_SSR.get() : nullptr;
+			passData.SSR = useSSR ? side.SSR : nullptr;
+			passData.Timer = side.Timer;
 			passData.LowerHemisphereColor = m_LowerHemisphereColor;
 			passData.LowerHemisphereIntensity = m_LowerHemisphereIntensity;
 			std::copy(std::begin(m_ClearColor), std::end(m_ClearColor), std::begin(passData.ClearColor));
 
-			m_ActivePath->Execute(passData);
+			side.Path->Execute(passData);
 		}
 
 		// Re-bind HDR framebuffer to ensure skybox, transparents and outlines render to correct target
...
 		// =====================================================================
 		if (m_ShowSkybox && m_Skybox)
 		{
+			GPUTimer::Scope scope(side.Timer, "Sky");
 			m_Skybox->Render(camera);
 		}
 
 		// Keep this picture for the reflections of the next frame (Chapter 49). Glass and outlines are not
 		// in the depth buffer, so their color would stick to the surfaces behind them
 		if (useSSR && pathReady)
-			m_SSR->StoreFrame(*m_HDRColorTexture, camera);
-		else if (m_SSR)
-			m_SSR->ForgetFrame();
+		{
+			GPUTimer::Scope scope(side.Timer, "SSR");
+			side.SSR->StoreFrame(*m_HDRColorTexture, camera);
+		}
+		else if (side.SSR)
+		{
+			side.SSR->ForgetFrame();
+		}
 
 		// =====================================================================
 		// 5. Transparent objects (same render path, blended over opaque + skybox)
 		// =====================================================================
 		if (pathReady)
 		{
-			m_ActivePath->ExecuteTransparent(passData);
+			GPUTimer::Scope scope(side.Timer, "Transparent");
+			side.Path->ExecuteTransparent(passData);
 		}
 
 		// =====================================================================
 		// 6. Stencil Outlines (rendered into HDR framebuffer)
 		// =====================================================================
-		RenderStencilOutline(scene, camera, renderer);
+		{
+			GPUTimer::Scope scope(side.Timer, "Outline");
+			RenderStencilOutline(scene, camera, renderer);
+		}
 
 		// Unbind HDR framebuffer
 		m_HDRFramebuffer->Unbind();
...
 		// =====================================================================
 		if (m_PostProcess && m_PostProcess->IsValid() && m_HDRColorTexture)
 		{
-			m_PostProcess->Process(m_HDRColorTexture, renderer, m_Width, m_Height);
+			m_PostProcess->Process(m_HDRColorTexture, renderer, m_Width, m_Height, side.Region, side.Timer);
 		}
 
 		// Re-enable depth test (post-processing disables it)
```

**Why does side B come first?** Both sides write into the same textures: the HDR color, the normals, the occlusion. After the frame, they contain what was drawn last. Our debug views show these textures, and there you expect the main path, side A.

**The shadow map** is measured by both timers at once. This is the reason for the timestamps: two `GL_TIME_ELAPSED` queries could not run at the same time. Each side would need the shadow map if it were alone, so the time counts for both.

**The black line** is what remains of the clear at the start. Each side ends one pixel before the seam. Without the line, you could not see the seam at all. We call `Unbind()` first, because the clear must reach the window. After a resize, another framebuffer may still be bound.

**Two scopes are called "SSR"**: the ray march in the path, and `StoreFrame()` here. The copy exists only for SSR, so it belongs to its price. The timer adds up passes with the same name.

`ForgetFrame()` now belongs to the side. If side B has no SSR for a while, its picture gets old, and side A does not care.

The next part takes the choice of a path out of `SetRenderPath()`, so that side B can use it too:

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		if (m_ActivePath)
 			m_ActivePath->OnDetach();
 
+		m_ActivePath = CreatePath(type);
+		m_CurrentPathType = type;
+		VP_CORE_INFO("Render path switched to: {}", m_ActivePath->GetName());
+	}
+
+	std::unique_ptr<RenderPath> SceneRenderer::CreatePath(RenderPathType& type) const
+	{
+		std::unique_ptr<RenderPath> path;
 		switch (type)
 		{
 		case RenderPathType::Forward:
-			m_ActivePath = std::make_unique<ForwardRenderPath>();
+			path = std::make_unique<ForwardRenderPath>();
 			break;
 		case RenderPathType::ForwardPlus:
-			m_ActivePath = std::make_unique<ForwardPlusRenderPath>();
+			path = std::make_unique<ForwardPlusRenderPath>();
 			break;
 		case RenderPathType::Deferred:
-			m_ActivePath = std::make_unique<DeferredRenderPath>();
+			path = std::make_unique<DeferredRenderPath>();
 			break;
 		}
 
-		m_ActivePath->OnAttach(m_Width, m_Height);
+		path->OnAttach(m_Width, m_Height);
 
 		// A path whose shaders failed to load would draw nothing (Chapter 46)
-		if (!m_ActivePath->IsValid() && type != RenderPathType::Forward)
-		{
-			VP_CORE_WARN("{} is not available, falling back to Forward", m_ActivePath->GetName());
-			m_ActivePath = std::make_unique<ForwardRenderPath>();
-			m_ActivePath->OnAttach(m_Width, m_Height);
+		if (!path->IsValid() && type != RenderPathType::Forward)
+		{
+			VP_CORE_WARN("{} is not available, falling back to Forward", path->GetName());
+			path = std::make_unique<ForwardRenderPath>();
+			path->OnAttach(m_Width, m_Height);
 			type = RenderPathType::Forward;
 		}
+		return path;
+	}
 
-		m_CurrentPathType = type;
-		VP_CORE_INFO("Render path switched to: {}", m_ActivePath->GetName());
+	void SceneRenderer::SetEnableComparison(bool enable)
+	{
+		if (enable == GetEnableComparison()) return;
+
+		if (enable)
+		{
+			m_ComparePath = CreatePath(m_ComparePathType);
+			m_CompareSSR = std::make_unique<SSREffect>(m_Width, m_Height);
+			m_CompareTimer = std::make_unique<GPUTimer>();
+		}
+		else
+		{
+			m_ComparePath->OnDetach();
+			m_ComparePath.reset();
+			m_CompareSSR.reset();
+			m_CompareTimer.reset();
+		}
+	}
+
+	void SceneRenderer::SetComparePath(RenderPathType type)
+	{
+		if (m_ComparePathType == type) return;
+
+		m_ComparePathType = type;
+		if (m_ComparePath)
+		{
+			m_ComparePath->OnDetach();
+			m_ComparePath = CreatePath(m_ComparePathType);
+		}
+	}
+
+	const char* SceneRenderer::GetComparePathName() const
+	{
+		return m_ComparePath ? m_ComparePath->GetName() : "None";
 	}
 
 	const char* SceneRenderer::GetRenderPathName() const
...
 		if (m_ActivePath)
 			m_ActivePath->OnResize(width, height);
 
+		// Resize side B of the comparison (Chapter 50)
+		if (m_ComparePath)
+		{
+			m_ComparePath->OnResize(width, height);
+			m_CompareSSR->OnResize(width, height);
+		}
+
 		// Resize post-processing
 		if (m_PostProcess)
 			m_PostProcess->OnResize(width, height);
...
 
 	void SceneRenderer::OnImGuiDebug()
 	{
-		if (m_ActivePath)
-			m_ActivePath->OnImGuiDebug();
+		// Both sides can show the same widgets, so each side gets IDs of its own (Chapter 50)
+		auto show = [](const char* name, RenderPath* path)
+		{
+			if (!path) return;
+			ImGui::PushID(name);
+			ImGui::SeparatorText(name);
+			path->OnImGuiDebug();
+			ImGui::PopID();
+		};
+		show("Side A", m_ActivePath.get());
+		show("Side B", m_ComparePath.get());
 	}
 
 	void SceneRenderer::SetIBLMaps(std::shared_ptr<Texture> irradiance,
```

`CreatePath()` takes the type as a reference. If the shaders of the wanted path do not load, it creates the forward path instead, as in **Chapter 46**, and changes the type. So the caller learns what it really got.

Side B exists only while the comparison is on. Its `SSREffect` needs two textures of the size of the window, and there is no reason to keep them for nothing.

**`OnResize()`** must reach side B too. If you forget it, `glCopyImageSubData()` in `StoreFrame()` copies between textures of different sizes, and OpenGL reports an error in every frame.

**`ImGui::PushID()`** solves a problem of the debug view. ImGui recognizes a widget by its label. Two checkboxes called "Light Heatmap" in one window would be the same checkbox. The ID in front of them makes the difference.

---

## Step 5: Sections and an Overlay

**Update `VizEngine/src/VizEngine/GUI/UIManager.h`:**

```diff
 // VizEngine/src/VizEngine/GUI/UIManager.h
+// Chapter 50: Render Path Comparison — default window places, overlay and sections added.
 
 #pragma once
 
...
 		void StartFixedWindow(const std::string& windowName, float width, float height);
 		void EndWindow();
 
+		// Chapter 50
+		// Place and size of the next window at its first start. After that, imgui.ini remembers them
+		void SetNextWindowPlace(float x, float y, float width, float height);
+		// Text over the scene, in the top right corner. Ignores the mouse. Close it with EndWindow()
+		void StartOverlay(const std::string& windowName);
+		// A collapsible part of a window. Call EndSection() only if this returns true.
+		// Widgets in different sections may have the same label
+		bool StartSection(const char* label, bool openAtFirst = false);
+		void EndSection();
+
 		// =========================================================================
 		// ImGui Widget Wrappers
 		// These forward to ImGui internally so consumers don't need ImGui access
```

**Update `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```diff
 	void UIManager::EndWindow()
 	{
 		ImGui::End();
+	}
+
+	void UIManager::SetNextWindowPlace(float x, float y, float width, float height)
+	{
+		ImGui::SetNextWindowPos(ImVec2(x, y), ImGuiCond_FirstUseEver);
+		ImGui::SetNextWindowSize(ImVec2(width, height), ImGuiCond_FirstUseEver);
+	}
+
+	void UIManager::StartOverlay(const std::string& windowName)
+	{
+		// The last argument says which point of the window is at this position: its top right corner
+		const float right = ImGui::GetIO().DisplaySize.x;
+		ImGui::SetNextWindowPos(ImVec2(right - 10.0f, 10.0f), ImGuiCond_Always, ImVec2(1.0f, 0.0f));
+		ImGui::SetNextWindowBgAlpha(0.6f);
+		ImGui::Begin(windowName.c_str(), nullptr, ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoInputs
+			| ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings);
+	}
+
+	bool UIManager::StartSection(const char* label, bool openAtFirst)
+	{
+		// Unlike CollapsingHeader(), a tree node makes its label a part of the ID of every widget inside
+		const bool open = ImGui::TreeNodeEx(label, ImGuiTreeNodeFlags_Framed
+			| (openAtFirst ? ImGuiTreeNodeFlags_DefaultOpen : ImGuiTreeNodeFlags_None));
+		// Keep room for the labels to the right of the widgets, however narrow the window is
+		if (open)
+			ImGui::PushItemWidth(-10.0f * ImGui::GetFontSize());
+		return open;
+	}
+
+	void UIManager::EndSection()
+	{
+		ImGui::PopItemWidth();
+		ImGui::TreePop();
 	}
 
 	// =========================================================================
```

**`ImGuiCond_FirstUseEver`** sets the place only if ImGui does not know the window yet. After that, the file `imgui.ini` in the folder of the program remembers where you moved it.

**Why not `CollapsingHeader()`?** It looks the same, but it does not change the IDs of the widgets inside. Our Lighting panel and our Bloom settings both have a slider called "Intensity". In two windows, that was no problem. In one window, moving one would move the other. A tree node puts its own label in front of each ID.

**`PushItemWidth()`** sets the width of the sliders and input fields. A negative value means "end this far from the right edge". Without it, a slider takes a fixed share of the window, and long labels such as "Small Light Range" are cut off.

**`StartOverlay()`** makes a window without a title bar that ignores the mouse, so it is never in your way. `ImGuiCond_Always` keeps it in the corner when the window changes its size.

---

## Step 6: Update SandboxApp

This step is long, but most of it moves code or deletes it. We start with the offscreen preview of **Chapter 27**. It draws the whole scene a second time with the plain forward shader, only to show it in a small panel. The comparison replaces it, and it would only disturb our measurements. The `Framebuffer` class stays, of course: `SceneRenderer` is built on it.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine.h>
 #include <VizEngine/OpenGL/Commons.h>
 #include <VizEngine/OpenGL/Texture3D.h>
+#include <VizEngine/OpenGL/GPUTimer.h>
 #include <VizEngine/Renderer/SceneRenderer.h>
 #include <VizEngine/Renderer/PostProcessPipeline.h>
 #include <VizEngine/Renderer/ShadowPass.h>
...
 		// =========================================================================
 		// Camera
 		// =========================================================================
-		m_Camera = VizEngine::Camera(45.0f, 800.0f / 800.0f, 0.1f, 100.0f);
+		m_Camera = VizEngine::Camera(45.0f, 1280.0f / 720.0f, 0.1f, 100.0f);
 		m_Camera.SetPosition(glm::vec3(0.0f, 6.0f, -15.0f));
 		m_Camera.SetRotation(-0.3f, 0.0f);  // Look slightly down, in radians
 
...
 		m_InstancedShader = std::make_shared<VizEngine::Shader>("resources/shaders/instanced.shader");
-
-		// =========================================================================
-		// Create Framebuffer for offscreen rendering
-		// =========================================================================
-		int fbWidth = 800;
-		int fbHeight = 800;
-
-		// Create color attachment (RGBA8)
-		m_FramebufferColor = std::make_shared<VizEngine::Texture>(
-			fbWidth, fbHeight,
-			GL_RGBA8,           // Internal format
-			GL_RGBA,            // Format
-			GL_UNSIGNED_BYTE    // Data type
-		);
-
-		// Create depth-stencil attachment (depth + stencil for outlines)
-		m_FramebufferDepth = std::make_shared<VizEngine::Texture>(
-			fbWidth, fbHeight,
-			GL_DEPTH24_STENCIL8,    // Internal format: 24-bit depth + 8-bit stencil
-			GL_DEPTH_STENCIL,       // Format
-			GL_UNSIGNED_INT_24_8    // Data type: packed 24+8
-		);
-
-		// Create framebuffer and attach textures
-		m_Framebuffer = std::make_shared<VizEngine::Framebuffer>(fbWidth, fbHeight);
-		m_Framebuffer->AttachColorTexture(m_FramebufferColor, 0);
-		m_Framebuffer->AttachDepthStencilTexture(m_FramebufferDepth);
-
-		// Verify framebuffer is complete
-		if (!m_Framebuffer->IsComplete())
-		{
-			VP_ERROR("Framebuffer is not complete!");
-			m_Framebuffer.reset();
-			m_ShowFramebufferTexture = false;
-		}
-		else
-		{
-			VP_INFO("Framebuffer created successfully: {}x{}", fbWidth, fbHeight);
-		}
 
 		// =========================================================================
...
 		// =========================================================================
 		// Engine Stats
 		// =========================================================================
-		m_FrameCount++;
 		m_FpsFrameCount++;
 		m_FpsUpdateTimer += deltaTime;
 
```

`OnRender()` gets short:

**Replace `OnRender()` in `Sandbox/src/SandboxApp.cpp`:**

```cpp
	void OnRender() override
	{
		auto& engine = VizEngine::Engine::Get();
		auto& renderer = engine.GetRenderer();

		// A minimized window has no area, so there is nothing to draw
		if (m_WindowWidth <= 0 || m_WindowHeight <= 0) return;

		// =========================================================================
		// Main Rendering Pipeline (Chapter 43: SceneRenderer)
		// =========================================================================
		if (m_SceneRenderer)
		{
			m_SceneRenderer->Render(m_Scene, m_Camera, renderer);
		}
	}
```

### One window for all settings

`OnImGuiRender()` is more than 600 lines long. We divide it: each panel becomes a function, and `OnImGuiRender()` becomes a list of them. A trick keeps the work small. We end the function where a panel ends, and start the next function where the next panel starts. The code of the panels stays where it is, and even its indentation stays the same.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 
 	void OnImGuiRender() override
 	{
-		auto& engine = VizEngine::Engine::Get();
-		auto& uiManager = engine.GetUIManager();
-		auto* postProcess = m_SceneRenderer ? m_SceneRenderer->GetPostProcess() : nullptr;
-
-		// =========================================================================
-		// Engine Stats Panel (toggle with F1)
-		// =========================================================================
-		if (m_ShowEngineStats)
-		{
-			uiManager.StartWindow("Engine Stats");
-
-			uiManager.Text("FPS: %.1f", m_CurrentFPS);
-			uiManager.Text("Delta: %.2f ms", engine.GetDeltaTime() * 1000.0f);
-			uiManager.Text("Frame: %llu", static_cast<unsigned long long>(m_FrameCount));
-			uiManager.Separator();
-			uiManager.Text("Window: %d x %d", m_WindowWidth, m_WindowHeight);
-			uiManager.Text("Render Path: %s", m_SceneRenderer ? m_SceneRenderer->GetRenderPathName() : "None");
-			uiManager.Separator();
-			uiManager.Text("Press F1 to toggle");
-
+		if (!m_SceneRenderer) return;
+		auto& uiManager = VizEngine::Engine::Get().GetUIManager();
+
+		// One window with a section for each topic (Chapter 50)
+		auto section = [&](const char* label, void (Sandbox::*draw)(VizEngine::UIManager&), bool openAtFirst = false)
+		{
+			if (uiManager.StartSection(label, openAtFirst))
+			{
+				(this->*draw)(uiManager);
+				uiManager.EndSection();
+			}
+		};
+
+		uiManager.SetNextWindowPlace(10.0f, 10.0f, 380.0f, 700.0f);
+		uiManager.StartWindow("Settings");
+		uiManager.Text("F1 stats, F2 compare, F3 debug views");
+		section("Render Path", &Sandbox::DrawRenderPath, true);
+		section("Scene Objects", &Sandbox::DrawSceneObjects);
+		section("Lighting", &Sandbox::DrawLighting);
+		section("Scene Controls", &Sandbox::DrawSceneControls);
+		section("Skybox", &Sandbox::DrawSkybox);
+		section("IBL", &Sandbox::DrawIBL);
+		section("HDR & Tone Mapping", &Sandbox::DrawToneMapping);
+		section("Post-Processing", &Sandbox::DrawPostProcessing);
+		section("Depth Prepass", &Sandbox::DrawDepthPrepass);
+		section("SSAO", &Sandbox::DrawSSAO);
+		section("SSR", &Sandbox::DrawSSR);
+		uiManager.EndWindow();
+
+		if (m_ShowDebugViews)
+		{
+			uiManager.SetNextWindowPlace(400.0f, 10.0f, 370.0f, 700.0f);
+			uiManager.StartWindow("Debug Views");
+			DrawDebugViews(uiManager);
 			uiManager.EndWindow();
 		}
 
-		// =========================================================================
-		// Framebuffer Texture Preview (toggle with F2)
-		// =========================================================================
-		if (m_ShowFramebufferTexture)
-		{
-			uiManager.StartFixedWindow("Offscreen Render", 360.0f, 420.0f);
-
-			if (m_FramebufferColor && m_Framebuffer)
-			{
-				// Image() takes the texture ID and the display size
-				unsigned int texID = m_FramebufferColor->GetID();
-
-				// Display at fixed size (framebuffer is 800x800, preview is 320x320)
-				float displaySize = 320.0f;
-				uiManager.Image(
-					reinterpret_cast<void*>(static_cast<uintptr_t>(texID)),
-					displaySize,
-					displaySize  // 1:1 aspect for square framebuffer
-				);
-
-				uiManager.Separator();
-				uiManager.Text("Framebuffer: %dx%d", m_Framebuffer->GetWidth(), m_Framebuffer->GetHeight());
-			}
-
-			uiManager.Checkbox("Show Preview", &m_ShowFramebufferTexture);
+		if (m_ShowEngineStats)
+		{
+			uiManager.StartOverlay("Stats");
+			DrawStats(uiManager);
 			uiManager.EndWindow();
 		}
+	}
 
-		// =========================================================================
-		// Shadow Map Preview (toggle with F3)
-		// =========================================================================
-		if (m_ShowShadowMap && m_SceneRenderer)
-		{
-			uiManager.StartFixedWindow("Shadow Map Debug", 360.0f, 420.0f);
-
-			auto* shadowPass = m_SceneRenderer->GetShadowPass();
-			if (shadowPass && shadowPass->IsValid())
-			{
-				unsigned int shadowTexID = shadowPass->GetShadowMap()->GetID();
-				float displaySize = 320.0f;
-				uiManager.Image(
-					reinterpret_cast<void*>(static_cast<uintptr_t>(shadowTexID)),
-					displaySize,
-					displaySize
-				);
-
-				uiManager.Separator();
-				uiManager.Text("Shadow Map: %dx%d", shadowPass->GetResolution(), shadowPass->GetResolution());
-			}
-			else
-			{
-				uiManager.Text("Shadow map not available");
-			}
-			uiManager.Checkbox("Show Shadow Map", &m_ShowShadowMap);
-
-			uiManager.EndWindow();
-		}
-
-		// =========================================================================
-		// Scene Objects Panel
-		// =========================================================================
-		uiManager.StartWindow("Scene Objects");
-
+	// Frame rate, and the GPU time of each pass (Chapter 50)
+	void DrawStats(VizEngine::UIManager& uiManager)
+	{
+		uiManager.Text("%.0f FPS, %d x %d", m_CurrentFPS, m_WindowWidth, m_WindowHeight);
+		uiManager.Separator();
+
+		const auto* timer = m_SceneRenderer->GetTimer();
+		const auto* compareTimer = m_SceneRenderer->GetCompareTimer();  // Null without a comparison
+
+		auto row = [&](const char* name, float time, float compareTime)
+		{
+			if (compareTimer)
+				uiManager.Text("%-13s %8.3f %8.3f", name, time, compareTime);
+			else
+				uiManager.Text("%-13s %8.3f", name, time);
+		};
+
+		if (compareTimer)
+			uiManager.Text("%-13s %8s %8s", "GPU ms", m_SceneRenderer->GetRenderPathName(), m_SceneRenderer->GetComparePathName());
+		else
+			uiManager.Text("%-13s %8s", "GPU ms", m_SceneRenderer->GetRenderPathName());
+
+		// The names that the engine gives to its passes, in the order of a frame
+		for (const char* name : { "Shadow", "Prepass", "G-buffer", "Light culling", "SSAO", "SSR", "Lighting",
+			"Sky", "Transparent", "Outline", "Bloom", "Tone mapping" })
+		{
+			row(name, timer->GetMilliseconds(name), compareTimer ? compareTimer->GetMilliseconds(name) : 0.0f);
+		}
+		uiManager.Separator();
+		row("Total", timer->GetTotalMilliseconds(), compareTimer ? compareTimer->GetTotalMilliseconds() : 0.0f);
+	}
+
+	// The textures between the passes (Chapter 50). With a comparison they belong to side A
+	void DrawDebugViews(VizEngine::UIManager& uiManager)
+	{
+		auto show = [&](const char* label, const std::shared_ptr<VizEngine::Texture>& texture)
+		{
+			if (!texture || !uiManager.StartSection(label)) return;
+
+			const float width = 320.0f;
+			uiManager.Image(reinterpret_cast<void*>(static_cast<uintptr_t>(texture->GetID())),
+				width, width * texture->GetHeight() / texture->GetWidth());
+			uiManager.Text("%d x %d", texture->GetWidth(), texture->GetHeight());
+			uiManager.EndSection();
+		};
+
+		show("Shadow map", m_SceneRenderer->GetShadowPass()->GetShadowMap());
+		// Negative components show black. Deferred has its own normals, see below
+		if (m_SceneRenderer->GetRenderPathType() != VizEngine::RenderPathType::Deferred)
+			show("World normals", m_SceneRenderer->GetDepthPrepass()->GetNormalTexture());
+		if (m_SceneRenderer->GetEnableSSAO())
+			show("SSAO (red: open, black: occluded)", m_SceneRenderer->GetSSAO()->GetTexture());
+		if (m_SceneRenderer->GetEnableSSR() && m_UseIBL)
+			show("SSR (what a mirror would show)", m_SceneRenderer->GetSSR()->GetTexture());
+
+		// Tiles, heatmap and G-buffer
+		m_SceneRenderer->OnImGuiDebug();
+	}
+
+	void DrawSceneObjects(VizEngine::UIManager& uiManager)
+	{
 		uiManager.Text("Objects (%zu)", m_Scene.Size());
 		uiManager.Separator();
 
```

`section` takes a **pointer to a member function**. `&Sandbox::DrawLighting` names the function, and `(this->*draw)(uiManager)` calls it on our object.

**`DrawStats()`** prints one line per pass. The font of ImGui gives every character the same width, so `%-13s` and `%8.3f` are enough to make columns. The names must match the ones that we gave to the scopes. A pass that did not run shows 0.

**`DrawDebugViews()`** collects the textures that had a place in four different panels before.

Now cut the panels apart. One of them does not become a section: **OpenGL Essentials**. It has the name of a part of this book, and its controls have little in common. You would look for a setting by what it changes, not by the chapter that added it:

- The **outline** marks the selected object, so it moves to **Scene Objects**.
- **Normal maps** and the **instancing demo** change the whole scene, so they move to **Scene Controls**.
- The hint about **transparency** goes away. It only pointed to the color in **Scene Objects**.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			newObj.Metallic = 0.5f;
 			newObj.Roughness = 0.3f;
 		}
+		uiManager.Separator();
 
-		uiManager.EndWindow();
-
-		// =========================================================================
-		// Lighting Panel
-		// =========================================================================
-		uiManager.StartWindow("Lighting");
-
+		uiManager.Text("Outline of the selected object (F5)");
+		uiManager.Checkbox("Enable Outlines", &m_EnableOutlines);
+		uiManager.ColorEdit4("Outline Color", &m_OutlineColor.x);
+		uiManager.SliderFloat("Outline Scale", &m_OutlineScale, 1.01f, 1.3f);
+	}
+
+	void DrawLighting(VizEngine::UIManager& uiManager)
+	{
 		uiManager.Text("Directional Light");
 		if (uiManager.DragFloat3("Direction", &m_Light.Direction.x, 0.01f, -1.0f, 1.0f))
 			m_SceneRenderer->SetDirectionalLight(m_Light);
...
 		smallLightsChanged |= uiManager.SliderFloat("Small Light Range", &m_SmallLightRange, 0.5f, 10.0f);
 		if (smallLightsChanged)
 			rebuildPointLights();
-		uiManager.EndWindow();
-
-		// =========================================================================
-		// Scene Controls Panel
-		// =========================================================================
-		uiManager.StartWindow("Scene Controls");
-
+	}
+
+	void DrawSceneControls(VizEngine::UIManager& uiManager)
+	{
 		uiManager.Text("Background");
 		uiManager.ColorEdit4("Clear Color", m_ClearColor);
 		uiManager.Separator();
...
 		{
 			m_Camera.SetPosition(camPos);
 		}
+		uiManager.Separator();
 
-		uiManager.EndWindow();
-
-		// =========================================================================
-		// Skybox Panel (toggle skybox with F4)
-		// =========================================================================
-		uiManager.StartWindow("Skybox");
+		uiManager.Text("Normal Mapping");
+		if (uiManager.Checkbox("Enable Normal Maps", &m_EnableNormalMaps))
+		{
+			// The renderer draws what the scene says, so change the scene
+			for (auto& obj : m_Scene)
+			{
+				for (const auto* material : { &m_Marble, &m_Damask, &m_Wicker, &m_Gold })
+				{
+					if (obj.TexturePtr == material->BaseColorTexture)
+						obj.NormalTexturePtr = m_EnableNormalMaps ? material->NormalTexture : nullptr;
+				}
+			}
+		}
+
+		// No controls after the instanced object was deleted
+		if (m_InstancedSceneIndex >= 0)
+		{
+			uiManager.Separator();
+			uiManager.Text("Instancing");
+			uiManager.Checkbox("Show Instancing Demo", &m_ShowInstancingDemo);
+			uiManager.ColorEdit3("Instance Color", &m_InstanceColor.x);
+			if (m_ShowInstancingDemo)
+				uiManager.Text("%d cubes, drawn in 1 draw call", m_InstanceCount);
+		}
+	}
+
+	void DrawSkybox(VizEngine::UIManager& uiManager)
+	{
 		uiManager.Checkbox("Show Skybox", &m_ShowSkybox);
 
 		if (m_SkyboxCubemap)
...
 		{
 			uiManager.Text("Cubemap: Not loaded");
 		}
+	}
 
-		uiManager.EndWindow();
-
-		// =========================================================================
-		// IBL Panel
-		// =========================================================================
-		uiManager.StartWindow("IBL");
+	void DrawIBL(VizEngine::UIManager& uiManager)
+	{
 		uiManager.Checkbox("Use IBL", &m_UseIBL);
 		uiManager.SliderFloat("IBL Intensity", &m_IBLIntensity, 0.0f, 2.0f);
 
...
 		uiManager.Text("Lower Hemisphere");
 		uiManager.ColorEdit3("Ground Color", &m_LowerHemisphereColor.x);
 		uiManager.SliderFloat("Ground Intensity", &m_LowerHemisphereIntensity, 0.0f, 1.0f);
+	}
 
-		uiManager.EndWindow();
-
-		// =========================================================================
-		// HDR & Tone Mapping Panel
-		// =========================================================================
-		uiManager.StartWindow("HDR & Tone Mapping");
-
+	void DrawToneMapping(VizEngine::UIManager& uiManager)
+	{
+		auto* postProcess = m_SceneRenderer->GetPostProcess();
 		if (postProcess)
 		{
 			int toneMode = postProcess->GetToneMappingMode();
...
 					(hdrFB->GetWidth() * hdrFB->GetHeight() * 6) / (1024.0f * 1024.0f));
 			}
 		}
+	}
 
-		uiManager.EndWindow();
-
-		// =========================================================================
-		// Post-Processing Panel
-		// =========================================================================
-		uiManager.StartWindow("Post-Processing");
-
+	void DrawPostProcessing(VizEngine::UIManager& uiManager)
+	{
+		auto* postProcess = m_SceneRenderer->GetPostProcess();
 		if (postProcess)
 		{
 			if (uiManager.CollapsingHeader("Bloom"))
```

The next block starts by deleting **OpenGL Essentials**. The four panels after it lose their preview images, and their code moves one level to the left. The new function `DrawRenderPath()` also holds the controls of the comparison:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 					postProcess->SetBrightness(brightness);
 			}
 		}
+	}
 
-		uiManager.EndWindow();
-
-		// =========================================================================
-		// OpenGL Essentials Panel
-		// =========================================================================
-		uiManager.StartWindow("OpenGL Essentials");
-
-		if (uiManager.CollapsingHeader("Stencil Outlines (Ch 32)"))
-		{
-			uiManager.Checkbox("Enable Outlines", &m_EnableOutlines);
-			uiManager.ColorEdit4("Outline Color", &m_OutlineColor.x);
-			uiManager.SliderFloat("Outline Scale", &m_OutlineScale, 1.01f, 1.3f);
-			uiManager.Text("Outline drawn on: %s",
-				(m_SelectedObject >= 0 && m_SelectedObject < static_cast<int>(m_Scene.Size()))
-					? m_Scene[static_cast<size_t>(m_SelectedObject)].Name.c_str()
-					: "None");
-			uiManager.Text("Toggle: F5");
-		}
-
-		if (uiManager.CollapsingHeader("Transparency (Ch 33)"))
-		{
-			uiManager.Text("Set alpha < 1.0 via Color in Scene Objects.");
-			uiManager.Text("Transparent objects are sorted back-to-front.");
-		}
-
-		if (uiManager.CollapsingHeader("Normal Mapping (Ch 34)"))
-		{
-			if (uiManager.Checkbox("Enable Normal Maps", &m_EnableNormalMaps))
-			{
-				// The renderer draws what the scene says, so change the scene
-				for (auto& obj : m_Scene)
-				{
-					for (const auto* material : { &m_Marble, &m_Damask, &m_Wicker, &m_Gold })
-					{
-						if (obj.TexturePtr == material->BaseColorTexture)
-							obj.NormalTexturePtr = m_EnableNormalMaps ? material->NormalTexture : nullptr;
-					}
-				}
-			}
-		}
-
-		// No section after the instanced object was deleted
-		if (m_InstancedSceneIndex >= 0 && uiManager.CollapsingHeader("Instancing (Ch 35)"))
-		{
-			uiManager.Checkbox("Show Instancing Demo", &m_ShowInstancingDemo);
-			uiManager.ColorEdit3("Instance Color", &m_InstanceColor.x);
-			if (m_ShowInstancingDemo)
-			{
-				uiManager.Text("Instances: %d cubes", m_InstanceCount);
-				uiManager.Text("Drawn in 1 draw call");
-			}
-		}
-
-		uiManager.EndWindow();
-
-		// =========================================================================
-		// Depth & Normal Prepass Panel (Chapter 45)
-		// =========================================================================
-		if (m_SceneRenderer)
-		{
-			uiManager.StartWindow("Depth Prepass");
-			bool enablePrepass = m_SceneRenderer->GetEnableDepthPrepass();
-			if (uiManager.Checkbox("Enable Depth Prepass", &enablePrepass))
-				m_SceneRenderer->SetEnableDepthPrepass(enablePrepass);
-
-			auto* prepass = m_SceneRenderer->GetDepthPrepass();
-			const bool pathNeedsPrepass = m_SceneRenderer->GetRenderPathType() == VizEngine::RenderPathType::ForwardPlus;
-			if (pathNeedsPrepass)
-				uiManager.Text("Always on: Forward+ needs it");
-			const bool pathHasGBuffer = m_SceneRenderer->GetRenderPathType() == VizEngine::RenderPathType::Deferred;
-			if (pathHasGBuffer)
-				uiManager.Text("Not used: Deferred has a G-buffer");
-			const bool ssaoNeedsPrepass = m_SceneRenderer->GetEnableSSAO() && !pathHasGBuffer;
-			if (ssaoNeedsPrepass && !pathNeedsPrepass)
-				uiManager.Text("On: SSAO needs it");
-			const bool ssrNeedsPrepass = m_SceneRenderer->GetEnableSSR() && m_UseIBL && !pathHasGBuffer;
-			if (ssrNeedsPrepass && !pathNeedsPrepass)
-				uiManager.Text("On: SSR needs it");
-			if (((enablePrepass && !pathHasGBuffer) || pathNeedsPrepass || ssaoNeedsPrepass || ssrNeedsPrepass) && prepass && prepass->IsValid())
-			{
-				auto normals = prepass->GetNormalTexture();
-				float aspect = static_cast<float>(normals->GetWidth()) / static_cast<float>(normals->GetHeight());
-				uiManager.Image(
-					reinterpret_cast<void*>(static_cast<uintptr_t>(normals->GetID())),
-					320.0f, 320.0f / aspect
-				);
-				uiManager.Text("World normals (negative components show black)");
-			}
-			uiManager.EndWindow();
-		}
-
-		// =========================================================================
-		// Ambient Occlusion Panel (Chapter 48)
-		// =========================================================================
-		if (m_SceneRenderer && m_SceneRenderer->GetSSAO())
-		{
-			auto* ssao = m_SceneRenderer->GetSSAO();
-			uiManager.StartWindow("SSAO");
-
-			bool enableSSAO = m_SceneRenderer->GetEnableSSAO();
-			if (uiManager.Checkbox("Enable SSAO", &enableSSAO))
-				m_SceneRenderer->SetEnableSSAO(enableSSAO);
-
-			float radius = ssao->GetRadius();
-			float bias = ssao->GetBias();
-			float power = ssao->GetPower();
-			int samples = ssao->GetSampleCount();
-			bool blur = ssao->GetEnableBlur();
-
-			if (uiManager.SliderFloat("Radius", &radius, 0.1f, 5.0f))
-				ssao->SetRadius(radius);
-			if (uiManager.SliderFloat("Bias", &bias, 0.0f, 0.2f))
-				ssao->SetBias(bias);
-			if (uiManager.SliderFloat("Power", &power, 0.5f, 4.0f))
-				ssao->SetPower(power);
-			if (uiManager.SliderInt("Samples", &samples, 1, VizEngine::SSAOEffect::MaxSamples))
-				ssao->SetSampleCount(samples);
-			if (uiManager.Checkbox("Blur", &blur))
-				ssao->SetEnableBlur(blur);
-
-			if (enableSSAO && ssao->IsValid())
-			{
-				auto occlusion = ssao->GetTexture();
-				float aspect = static_cast<float>(occlusion->GetWidth()) / static_cast<float>(occlusion->GetHeight());
-				uiManager.Image(
-					reinterpret_cast<void*>(static_cast<uintptr_t>(occlusion->GetID())),
-					320.0f, 320.0f / aspect
-				);
-				uiManager.Text("Red: open, black: occluded (one channel)");
-			}
-			uiManager.EndWindow();
-		}
-
-		// =========================================================================
-		// Screen-Space Reflections Panel (Chapter 49)
-		// =========================================================================
-		if (m_SceneRenderer && m_SceneRenderer->GetSSR())
-		{
-			auto* ssr = m_SceneRenderer->GetSSR();
-			uiManager.StartWindow("SSR");
-
-			bool enableSSR = m_SceneRenderer->GetEnableSSR();
-			if (uiManager.Checkbox("Enable SSR", &enableSSR))
-				m_SceneRenderer->SetEnableSSR(enableSSR);
-
-			int steps = ssr->GetStepCount();
-			float maxDistance = ssr->GetMaxDistance();
-			float thickness = ssr->GetThickness();
-
-			if (uiManager.SliderInt("Steps", &steps, 8, 256))
-				ssr->SetStepCount(steps);
-			if (uiManager.SliderFloat("Max Distance", &maxDistance, 1.0f, 50.0f))
-				ssr->SetMaxDistance(maxDistance);
-			if (uiManager.SliderFloat("Thickness", &thickness, 0.01f, 2.0f))
-				ssr->SetThickness(thickness);
-
-			if (!m_UseIBL)
-			{
-				uiManager.Text("Off: SSR replaces a part of the IBL");
-			}
-			else if (enableSSR && ssr->IsValid())
-			{
-				auto reflections = ssr->GetTexture();
-				float aspect = static_cast<float>(reflections->GetWidth()) / static_cast<float>(reflections->GetHeight());
-				uiManager.Image(
-					reinterpret_cast<void*>(static_cast<uintptr_t>(reflections->GetID())),
-					320.0f, 320.0f / aspect
-				);
-				uiManager.Text("What a mirror at each pixel would show");
-			}
-			uiManager.EndWindow();
-		}
-
-		// =========================================================================
-		// Render Path Panel (Chapter 46)
-		// =========================================================================
-		if (m_SceneRenderer)
-		{
-			uiManager.StartWindow("Render Path");
-			const char* const paths[] = { "Forward", "Forward+", "Deferred" };
-			int path = static_cast<int>(m_SceneRenderer->GetRenderPathType());
-			if (uiManager.Combo("Path", &path, paths, 3))
-				m_SceneRenderer->SetRenderPath(static_cast<VizEngine::RenderPathType>(path));
-			uiManager.EndWindow();
-
-			m_SceneRenderer->OnImGuiDebug();
-		}
+	void DrawDepthPrepass(VizEngine::UIManager& uiManager)
+	{
+		bool enablePrepass = m_SceneRenderer->GetEnableDepthPrepass();
+		if (uiManager.Checkbox("Enable Depth Prepass", &enablePrepass))
+			m_SceneRenderer->SetEnableDepthPrepass(enablePrepass);
+
+		const auto path = m_SceneRenderer->GetRenderPathType();
+		if (path == VizEngine::RenderPathType::ForwardPlus)
+			uiManager.Text("Always on: Forward+ needs it");
+		else if (path == VizEngine::RenderPathType::Deferred)
+			uiManager.Text("Not used: Deferred has a G-buffer");
+		else if (m_SceneRenderer->GetEnableSSAO() || (m_SceneRenderer->GetEnableSSR() && m_UseIBL))
+			uiManager.Text("On: SSAO or SSR needs it");
+	}
+
+	void DrawSSAO(VizEngine::UIManager& uiManager)
+	{
+		auto* ssao = m_SceneRenderer->GetSSAO();
+
+		bool enableSSAO = m_SceneRenderer->GetEnableSSAO();
+		if (uiManager.Checkbox("Enable SSAO", &enableSSAO))
+			m_SceneRenderer->SetEnableSSAO(enableSSAO);
+
+		float radius = ssao->GetRadius();
+		float bias = ssao->GetBias();
+		float power = ssao->GetPower();
+		int samples = ssao->GetSampleCount();
+		bool blur = ssao->GetEnableBlur();
+
+		if (uiManager.SliderFloat("Radius", &radius, 0.1f, 5.0f))
+			ssao->SetRadius(radius);
+		if (uiManager.SliderFloat("Bias", &bias, 0.0f, 0.2f))
+			ssao->SetBias(bias);
+		if (uiManager.SliderFloat("Power", &power, 0.5f, 4.0f))
+			ssao->SetPower(power);
+		if (uiManager.SliderInt("Samples", &samples, 1, VizEngine::SSAOEffect::MaxSamples))
+			ssao->SetSampleCount(samples);
+		if (uiManager.Checkbox("Blur", &blur))
+			ssao->SetEnableBlur(blur);
+	}
+
+	void DrawSSR(VizEngine::UIManager& uiManager)
+	{
+		auto* ssr = m_SceneRenderer->GetSSR();
+
+		bool enableSSR = m_SceneRenderer->GetEnableSSR();
+		if (uiManager.Checkbox("Enable SSR", &enableSSR))
+			m_SceneRenderer->SetEnableSSR(enableSSR);
+		if (!m_UseIBL)
+			uiManager.Text("Off: SSR replaces a part of the IBL");
+
+		int steps = ssr->GetStepCount();
+		float maxDistance = ssr->GetMaxDistance();
+		float thickness = ssr->GetThickness();
+
+		if (uiManager.SliderInt("Steps", &steps, 8, 256))
+			ssr->SetStepCount(steps);
+		if (uiManager.SliderFloat("Max Distance", &maxDistance, 1.0f, 50.0f))
+			ssr->SetMaxDistance(maxDistance);
+		if (uiManager.SliderFloat("Thickness", &thickness, 0.01f, 2.0f))
+			ssr->SetThickness(thickness);
+	}
+
+	// Path selection (Chapter 46) and comparison (Chapter 50)
+	void DrawRenderPath(VizEngine::UIManager& uiManager)
+	{
+		const char* const paths[] = { "Forward", "Forward+", "Deferred" };
+		int path = static_cast<int>(m_SceneRenderer->GetRenderPathType());
+		if (uiManager.Combo("Path", &path, paths, 3))
+			m_SceneRenderer->SetRenderPath(static_cast<VizEngine::RenderPathType>(path));
+
+		bool compare = m_SceneRenderer->GetEnableComparison();
+		if (uiManager.Checkbox("Compare", &compare))
+			m_SceneRenderer->SetEnableComparison(compare);
+		if (!compare) return;
+
+		float seam = m_SceneRenderer->GetSeam();
+		if (uiManager.SliderFloat("Seam", &seam, 0.0f, 1.0f))
+			m_SceneRenderer->SetSeam(seam);
+
+		uiManager.Text("Side B, right of the seam:");
+		int comparePath = static_cast<int>(m_SceneRenderer->GetComparePathType());
+		if (uiManager.Combo("Path B", &comparePath, paths, 3))
+			m_SceneRenderer->SetComparePath(static_cast<VizEngine::RenderPathType>(comparePath));
+
+		bool compareSSAO = m_SceneRenderer->GetCompareSSAO();
+		if (uiManager.Checkbox("SSAO B", &compareSSAO))
+			m_SceneRenderer->SetCompareSSAO(compareSSAO);
+
+		bool compareSSR = m_SceneRenderer->GetCompareSSR();
+		if (uiManager.Checkbox("SSR B", &compareSSR))
+			m_SceneRenderer->SetCompareSSR(compareSSR);
 	}
 
 	// Copies a preset of the factory into the surface of an object (Chapter 42)
 	void DrawPresets(VizEngine::UIManager& uiManager, VizEngine::SceneObject& obj)
 	{
```

SSAO and SSR for side A have their switches in their own sections, as before. The two checkboxes here are for side B.

The rest is keys, members and the size of the window:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 					VP_INFO("Engine Stats: {}", m_ShowEngineStats ? "ON" : "OFF");
 					return true;  // Consumed
 				}
-				// F2 toggles Framebuffer Preview
-				if (event.GetKeyCode() == VizEngine::KeyCode::F2 && !event.IsRepeat())
-				{
-					m_ShowFramebufferTexture = !m_ShowFramebufferTexture;
-					VP_INFO("Framebuffer Preview: {}", m_ShowFramebufferTexture ? "ON" : "OFF");
+				// F2 toggles the comparison of two render paths
+				if (event.GetKeyCode() == VizEngine::KeyCode::F2 && !event.IsRepeat() && m_SceneRenderer)
+				{
+					m_SceneRenderer->SetEnableComparison(!m_SceneRenderer->GetEnableComparison());
+					VP_INFO("Comparison: {}", m_SceneRenderer->GetEnableComparison() ? "ON" : "OFF");
 					return true;  // Consumed
 				}
-				// F3 toggles Shadow Map Preview
+				// F3 toggles the debug views
 				if (event.GetKeyCode() == VizEngine::KeyCode::F3 && !event.IsRepeat())
 				{
-					m_ShowShadowMap = !m_ShowShadowMap;
-					VP_INFO("Shadow Map Preview: {}", m_ShowShadowMap ? "ON" : "OFF");
+					m_ShowDebugViews = !m_ShowDebugViews;
+					VP_INFO("Debug Views: {}", m_ShowDebugViews ? "ON" : "OFF");
 					return true;  // Consumed
 				}
 				// F4 toggles Skybox
...
 	std::shared_ptr<VizEngine::Mesh> m_CubeMesh;
 	std::shared_ptr<VizEngine::Mesh> m_PlaneMesh;
 
-	// Framebuffer for offscreen rendering
-	std::shared_ptr<VizEngine::Framebuffer> m_Framebuffer;
-	std::shared_ptr<VizEngine::Texture> m_FramebufferColor;
-	std::shared_ptr<VizEngine::Texture> m_FramebufferDepth;
-	bool m_ShowFramebufferTexture = true;
-
-	// Shadow map preview
-	bool m_ShowShadowMap = false;
+	// Shadow map, normals, occlusion and other textures (Chapter 50)
+	bool m_ShowDebugViews = false;
 
 	// Skybox
 	std::shared_ptr<VizEngine::Texture> m_SkyboxCubemap;
...
 
 	// Engine stats
 	bool m_ShowEngineStats = true;
-	uint64_t m_FrameCount = 0;
 	float m_FpsUpdateTimer = 0.0f;
 	int m_FpsFrameCount = 0;
 	float m_CurrentFPS = 0.0f;
-	int m_WindowWidth = 800;
-	int m_WindowHeight = 800;
+	int m_WindowWidth = 1280;
+	int m_WindowHeight = 720;
 
 	// Camera controller settings
 	float m_MoveSpeed = 5.0f;
...
 std::unique_ptr<VizEngine::Application> VizEngine::CreateApplication(VizEngine::EngineConfig& config)
 {
 	config.Title = "Sandbox - VizPsyche";
-	config.Width = 800;
-	config.Height = 800;
+	config.Width = 1280;
+	config.Height = 720;
 	return std::make_unique<Sandbox>();
 }
```

800x800 was fine for one scene. Two sides, a settings window and a table need more width.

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

1. **Look at the windows.** The settings are on the left, and the table of GPU times is at the top right. **F1** hides the table, **F3** opens the debug views.
2. **Find the old controls.** The outline is in **Scene Objects** now. **Enable Normal Maps** and **Show Instancing Demo** are in **Scene Controls**. Earlier chapters name the panel **OpenGL Essentials** for them.
3. **Press F2.** A black line appears in the middle, and the table gets a second column. The left side is still the path from before.
4. **Choose Deferred as Path B, and move Seam.** The picture does not change. Only the line moves.
5. **Clear SSR B.** Now the seam cuts through the reflections. In the table, the row "SSR" of the right side drops to 0.
6. **Resize the window** while the comparison is on. There are no OpenGL errors in the console.
7. **Open the debug views** with **F3**. "Side A" and "Side B" each have the views of their own path.
8. **Set both sides to the same path.** The two columns should be almost equal. What remains is the precision of your measurement.

| Before | After |
|---|---|
| ![About a dozen ImGui windows on top of each other. Only the last one can be read](../images/50-ui-before.png) | ![One Settings window with a list of closed sections, and a table of GPU times in the upper right corner](../images/50-ui-after.png) |

The left picture shows the Sandbox before this chapter at its very first start, when no `imgui.ini` exists. On the right are the same settings today.

![The Sandbox with the comparison on. A black line runs down the middle. The duck, the glass pane and the floor continue across it without a visible step. The table shows a column for Forward and one for Deferred](../images/50-seam-paths.png)

This is Forward on the left and Deferred on the right. You see the line, but no difference. Two very different algorithms agree. If you subtract the two pictures, a few pixels are left: in a test at 960x720 with instanced cubes and 64 small lights, 28 of 691,200 pixels differed by more than 8 of 255. They come from the rounded values in the G-buffer (**Chapter 47**). Forward and Forward+ were equal in every pixel.

![The gold sphere from a low camera, cut by the seam. Left of the line, its lower half reflects the bright marble. Right of the line, it is brown](../images/50-seam-ssr.png)

Here both sides use Forward+, but **SSR B** is off. The camera is close to the floor, and the seam goes through the gold sphere. In the table, you can read what the reflections cost: the row "SSR" has a time only on the left.

---

## Reading the Numbers

Before you trust a number, prepare the measurement:

- **Switch VSync off**: `config.VSync = false;` in `CreateApplication()`. With VSync, the GPU has a lot of free time, and our short passes took longer: the prepass 0.073 instead of 0.048 ms. The likely reason is that a GPU without much work lowers its clock.
- **Keep the scene still.** Set **Rotation Speed** to 0 and do not move the camera.
- **Ignore small differences.** In our tests, the same pass varied by about 0.01 ms from run to run.

| No small lights | 1024 small lights |
|---|---|
| ![Table of GPU times for Forward and Forward+. SSR is the largest row, and the totals are almost equal](../images/50-times-default.png) | ![The same table with 1024 small lights. The row Lighting is by far the largest for Forward, and small for Forward+](../images/50-times-lights.png) |

In both tables, the left column is Forward and the right one is Forward+, in a window of 960x720. For the second one, **Small Lights** in the section **Lighting** is at 1024. The next numbers were measured at 1920x1080 on an NVIDIA RTX 5080, from the start position of the camera, with SSAO and SSR on and the outline off:

| Small lights | Forward | Forward+ | Deferred |
|---|---|---|---|
| 0 | 0.87 ms | 0.90 ms | 0.92 ms |
| 32 | 0.93 ms | 0.95 ms | 0.97 ms |
| 64 | 1.01 ms | 0.97 ms | 0.99 ms |
| 128 | 1.16 ms | 0.99 ms | 1.01 ms |
| 256 | 1.48 ms | 1.05 ms | 1.06 ms |
| 1024 | 3.36 ms | 1.41 ms | 1.42 ms |

The totals say which path wins. The passes say why:

| Pass | Forward, 0 lights | Forward+, 0 lights | Forward, 1024 | Forward+, 1024 |
|---|---|---|---|---|
| Prepass | 0.03 ms | 0.03 ms | 0.03 ms | 0.03 ms |
| Light culling | 0 | 0.03 ms | 0 | 0.08 ms |
| SSAO | 0.20 ms | 0.20 ms | 0.20 ms | 0.20 ms |
| SSR | 0.40 ms | 0.40 ms | 0.42 ms | 0.42 ms |
| Lighting | 0.08 ms | 0.08 ms | 2.09 ms | 0.44 ms |
| Transparent | 0.02 ms | 0.02 ms | 0.48 ms | 0.09 ms |
| Bloom | 0.10 ms | 0.10 ms | 0.10 ms | 0.10 ms |

**With few lights, the path hardly matters.** The lighting takes 0.08 ms. No path can save more than that.

**The effects matter more.** SSAO and SSR together need about 0.6 of 0.9 ms. With both switched off, the Forward+ frame takes 0.29 ms. If this scene were too slow, changing the path would be the wrong place to start.

**With many lights, everything turns around.** Forward calculates every light for every pixel, and "Lighting" grows to about 2 ms. Even the glass pane and the vase cost 0.48 ms. Forward+ pays 0.08 ms for the culling and saves more than 1.6 ms of lighting.

**Deferred does not win here.** It uses the same light culling as Forward+, and our scene has few triangles, so the prepass that it avoids is cheap. **Chapter 47** names the cases where this changes.

This is the idea to keep from this chapter: **measure each pass before you optimize.** The slow part is often not the one you suspect.

---

## Step 7: Choose the Default

The engine starts with Forward. Is that still right?

Forward+ costs 0.03 ms more in our start scene. That is the price of the culling. In return, it is faster from about 64 small lights on, and it saves almost 2 ms with 1024. A small fixed cost protects us from a large one, so we take it.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 		bool m_EnableSSR = true;
 		std::unique_ptr<PostProcessPipeline> m_PostProcess;
 
-		RenderPathType m_CurrentPathType = RenderPathType::Forward;
+		RenderPathType m_CurrentPathType = RenderPathType::ForwardPlus;  // Chapter 50
 		std::unique_ptr<GPUTimer> m_Timer;                             // Chapter 50
 
 		// Side B of the comparison (Chapter 50). The pointers are null while it is off
```

One line is enough, because the constructor asks `CreatePath()`. If the compute shader does not load, the engine still starts with Forward, and the console has a warning.

Build again. The table shows **Forward+** at the start.

This is a decision for our scene and our GPU. If your numbers say something else, choose another default.

---

## Limits of the Method

- **The comparison draws everything twice.** The frame rate drops, but the times of each side are those of a normal frame.
- **One GPU, one scene.** A GPU in a laptop or a phone has other strong and weak points. A scene with millions of triangles too.
- **Only the GPU.** If the CPU is the slow part, our table does not show it. Then the GPU waits for commands, and this wait is a part of the times. A sign for that: the times grow with every object that you add, even with objects outside of the picture.
- **Only passes with a scope are counted.** The user interface is not in the total.
- **The borders between passes are not sharp.** A GPU works on several things at once. A timestamp waits for everything before it, but the next pass may have started already.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The frame rate drops as soon as the timer runs | `GL_QUERY_RESULT` is read before the result is ready | Ask `GL_QUERY_RESULT_AVAILABLE` first |
| All times are 0 | `EndFrame()` is not called, or half a second has not passed yet | Call it once per frame, after the last pass |
| `GL_INVALID_VALUE` in every frame after a resize | Side B kept its old size | Resize its path and its `SSREffect` too |
| Bloom is wrong on one side | The scissor test was already on when the bloom ran | Switch it on just before tone mapping |
| One side is black | A clear without the scissor test wiped it | Clear after `EnableScissorTest()` |
| Reflections on one side show the settings of the other | Both sides share one `SSREffect` | Give each side its own |
| Two sliders move together | Same label in the same window | Put them into different sections, or use `PushID()` |
| The windows still lie on top of each other | You moved them, and `imgui.ini` remembers | Close the program and delete `imgui.ini` next to it |

---

## Milestone

**Chapter 50 Complete — Render Path Comparison**

At this point, your engine has:

**A timer for the GPU** that never makes the CPU wait.

**Two render paths in one window**, with a seam that proves that they agree.

**A default path that was chosen with numbers.**

**A user interface with order**: settings, debug views and statistics.

This is also the end of Part XII. The renderer has three paths, two screen-space effects, shadows, image-based lighting and post-processing, and you can see the price of each part.

---

## Exercises

1. **Where do the lines cross?** Compare Forward with Forward+ for 0, 16, 64, 256 and 1024 small lights. Write down the time of **Lighting** and add **Light culling** to it, because only Forward+ needs it. From which number on is Forward+ faster on your GPU? Do it again with a much smaller window, and explain the difference.
2. **The bad frames.** An average hides a single slow frame. Let `GPUTimer` also keep the longest time of each pass since the last update, and show it in a column of its own. *Check:* in a quiet scene, both columns are close, except for a jump in a different pass now and then. That is probably another program that uses the GPU. Then move the camera quickly, and see which pass gets slower again and again.

---

## What's Next

Look at `SceneObject`. It has a mesh, a transform, eight fields for its material, and a number for instancing. An invisible trigger or a light would carry all of that with it, and every new feature adds another field to every object.

**Chapter 51: ECS with EnTT** starts Part XIII. It moves the objects into a new storage, where new behavior is a small component of its own instead of another field.

> **Next:** [Chapter 51: ECS with EnTT](51_ECSWithEnTT.md)

> **Previous:** [Chapter 49: Screen-Space Reflections](49_ScreenSpaceReflections.md)

> **Index:** [Table of Contents](INDEX.md)
