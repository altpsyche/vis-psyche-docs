\newpage

# Chapter 35: Instancing

Render hundreds or thousands of identical meshes in a single draw call by leveraging GPU instancing. By the end of this chapter, you will have a working instanced rendering pipeline that draws a 10x10 grid of cubes with one `glDrawElementsInstanced` call, and a second depth shader that gives the cubes shadows.

---

## The Draw Call Bottleneck

Every time you call `glDrawElements`, the CPU must validate state, push commands to the driver, and synchronize with the GPU. For a scene with one cube that is fine. For a forest of 10,000 trees, each requiring its own draw call, the CPU becomes the bottleneck long before the GPU breaks a sweat.

| Approach | Draw Calls for 100 Cubes | CPU Overhead |
|----------|--------------------------|--------------|
| Naive loop | 100 | High -- 100 state validations |
| Instancing | **1** | Minimal -- single validation |

> [!NOTE]
> The GPU is massively parallel and can shade millions of vertices per frame. The real cost of rendering many identical objects is usually on the **CPU side** -- preparing and issuing draw calls, not the shading itself.

Instancing solves this by telling the GPU: "Here is one mesh. Here are N transforms. Draw it N times in a single call." The per-instance data (model matrices, colors, etc.) is stored in a vertex buffer and read via vertex attributes, with `glVertexAttribDivisor` controlling how fast the attribute pointer advances.

---

## Theory

### glDrawElementsInstanced

The instanced variant of `glDrawElements` takes one additional parameter -- the **instance count**:

```cpp
glDrawElementsInstanced(GL_TRIANGLES, indexCount, GL_UNSIGNED_INT, nullptr, instanceCount);
```

The GPU executes the vertex shader up to `indexCount * instanceCount` times. Each invocation receives the built-in variable `gl_InstanceID` (0 to instanceCount-1), which you can use to index into per-instance data.

### glVertexAttribDivisor

By default, vertex attributes advance once per **vertex** (divisor = 0). Setting the divisor to 1 makes the attribute advance once per **instance** instead:

```cpp
glVertexAttribDivisor(attribIndex, 1);  // Advance once per instance
```

| Divisor | Behaviour |
|---------|-----------|
| 0 | Advance per vertex (default) |
| 1 | Advance per instance |
| N | Advance every N instances |

### Passing a mat4 as Vertex Attributes

A `mat4` is 16 floats, but a single vertex attribute slot can hold at most 4 floats (a `vec4`). The solution is to split the matrix across **4 consecutive attribute locations**, each carrying one column:

| Attribute Location | Data |
|-------------------|------|
| 6 | Column 0 (`vec4`) |
| 7 | Column 1 (`vec4`) |
| 8 | Column 2 (`vec4`) |
| 9 | Column 3 (`vec4`) |

In the vertex shader, you reconstruct the matrix:

```glsl
mat4 model = mat4(aInstanceModel0, aInstanceModel1,
                  aInstanceModel2, aInstanceModel3);
```

> [!IMPORTANT]
> You must call `glVertexAttribDivisor` on **each** of the 4 attribute locations (6, 7, 8, 9). Missing even one will cause that column to advance per-vertex instead of per-instance, producing scrambled transforms.

---

## Architecture Overview

The instancing pipeline touches four layers of the engine:

```
Renderer::DrawInstanced()          <-- Issues glDrawElementsInstanced
    |
VertexArray::LinkInstanceBuffer()  <-- Configures per-instance attributes + divisor
    |
VertexBuffer (instance VBO)        <-- Stores N x mat4 transforms
    |
instanced.shader                   <-- Reads per-instance model matrix at locations 6-9
```

The Sandbox demo generates a grid of transforms, uploads them to a VBO, links the VBO to the mesh's VAO with `LinkInstanceBuffer`, and renders the entire grid with a single `DrawInstanced` call. The shadow pass draws the same grid once more, with `shadow_depth_instanced.shader`.

---

## Step 1: DrawInstanced on Renderer

Add the instanced draw call to the `Renderer` class. It mirrors the existing `Draw` method but calls `glDrawElementsInstanced` with an instance count.

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.h`:**

```diff
         void SetBlendFunc(unsigned int src, unsigned int dst);

+        // =====================================================================
+        // Chapter 35: Instancing
+        // =====================================================================
+
+        void DrawInstanced(const VertexArray& va, const IndexBuffer& ib,
+                           const Shader& shader, int instanceCount) const;
+
         // Viewport stack for safe state management
         void PushViewport();
```

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.cpp`:**

```diff
     }

+    // =========================================================================
+    // Chapter 35: Instancing
+    // =========================================================================
+
+    void Renderer::DrawInstanced(const VertexArray& va, const IndexBuffer& ib,
+                                 const Shader& shader, int instanceCount) const
+    {
+        shader.Bind();
+        va.Bind();
+        ib.Bind();
+
+        glDrawElementsInstanced(GL_TRIANGLES, ib.GetCount(), GL_UNSIGNED_INT, nullptr, instanceCount);
+    }
+
 }  // namespace VizEngine
```

The method is intentionally simple. It binds the shader, VAO, and IBO -- exactly like `Draw` -- but calls the instanced variant. The GPU uses the per-instance attribute data already configured on the VAO to differentiate each instance.

> [!TIP]
> Compare `Draw` and `DrawInstanced` side by side. The only difference is the final OpenGL call. All the instancing "magic" lives in the VAO configuration (Step 2) and the shader (Step 3).

---

## Step 2: LinkInstanceBuffer on VertexArray

The existing `LinkVertexBuffer` always starts attribute indices at 0 and uses a divisor of 0 (per-vertex). For instancing, you need to:

1. Start at an arbitrary attribute index (e.g., 6, after the mesh's own attributes)
2. Set `glVertexAttribDivisor` to 1 for each attribute

**Update `VizEngine/src/VizEngine/OpenGL/VertexArray.h`:**

```diff
         void LinkVertexBuffer(const VertexBuffer& vb, const VertexBufferLayout& layout) const;

+        // Chapter 35: Links a per-instance VBO with glVertexAttribDivisor
+        void LinkInstanceBuffer(const VertexBuffer& instanceBuffer, const VertexBufferLayout& layout,
+                                unsigned int startAttribIndex) const;
+
         unsigned int GetID() const { return m_vao; }
```

**Update `VizEngine/src/VizEngine/OpenGL/VertexArray.cpp`:**

```diff
     }

+    // Chapter 35: Links a per-instance VBO with glVertexAttribDivisor
+    void VertexArray::LinkInstanceBuffer(const VertexBuffer& instanceBuffer,
+                                          const VertexBufferLayout& layout,
+                                          unsigned int startAttribIndex) const
+    {
+        Bind();
+        instanceBuffer.Bind();
+        const auto& elements = layout.GetElements();
+        unsigned int offset = 0;
+        for (unsigned int i = 0; i < elements.size(); i++)
+        {
+            unsigned int attribIndex = startAttribIndex + i;
+            const auto& element = elements[i];
+            glEnableVertexAttribArray(attribIndex);
+            glVertexAttribPointer(attribIndex, element.count, element.type, element.normalised,
+                                  layout.GetStride(), reinterpret_cast<const void*>(static_cast<size_t>(offset)));
+            glVertexAttribDivisor(attribIndex, 1);  // Advance once per instance
+            offset += element.count * VertexBufferElement::GetSizeOfType(element.type);
+        }
+    }
+
 }  // namespace VizEngine
```

### How It Works

The method iterates through the layout elements (4 entries for a mat4, each with `count = 4` floats). For each element it:

1. **Enables** the attribute at `startAttribIndex + i`
2. **Configures** the pointer with the layout's stride and the running byte offset
3. **Sets the divisor to 1** so the attribute advances per-instance, not per-vertex

The stride for a `mat4` layout is `4 * 4 * sizeof(float) = 64 bytes`, which is exactly `sizeof(glm::mat4)`. Each column occupies 16 bytes within that stride.

> [!NOTE]
> The VAO remembers the divisor setting. Once you call `LinkInstanceBuffer`, the VAO is permanently configured for instancing on those attribute slots. You do not need to re-set the divisor before each draw call.

---

## Step 3: The Instanced Shader

The instanced shader reads per-vertex mesh data from locations 0-5 (position, normal, color, texcoords, tangent, bitangent) and per-instance model matrix data from locations 6-9. It applies basic Blinn-Phong lighting.

**Create `VizEngine/src/resources/shaders/instanced.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 35: Instanced rendering shader
// Per-vertex attributes (from mesh VBO)
layout(location = 0) in vec4 aPos;
layout(location = 1) in vec3 aNormal;
layout(location = 2) in vec4 aColor;
layout(location = 3) in vec2 aTexCoords;
layout(location = 4) in vec3 aTangent;
layout(location = 5) in vec3 aBitangent;

// Per-instance attributes (from instance VBO, 4 vec4s = one mat4)
layout(location = 6) in vec4 aInstanceModel0;
layout(location = 7) in vec4 aInstanceModel1;
layout(location = 8) in vec4 aInstanceModel2;
layout(location = 9) in vec4 aInstanceModel3;

out vec3 v_WorldPos;
out vec3 v_Normal;
out vec2 v_TexCoords;

uniform mat4 u_View;
uniform mat4 u_Projection;

void main()
{
    // Reconstruct model matrix from per-instance attributes
    mat4 instanceModel = mat4(
        aInstanceModel0,
        aInstanceModel1,
        aInstanceModel2,
        aInstanceModel3
    );

    vec4 worldPos = instanceModel * aPos;
    v_WorldPos = worldPos.xyz;

    // Compute normal matrix from instance model (for uniform scaling this is sufficient)
    mat3 normalMatrix = mat3(instanceModel);
    v_Normal = normalize(normalMatrix * aNormal);

    v_TexCoords = aTexCoords;

    gl_Position = u_Projection * u_View * worldPos;
}


#shader fragment
#version 460 core

out vec4 FragColor;

in vec3 v_WorldPos;
in vec3 v_Normal;
in vec2 v_TexCoords;

// Simple directional lighting for instanced objects
uniform vec3 u_DirLightDirection;
uniform vec3 u_DirLightColor;
uniform vec3 u_ViewPos;
uniform vec3 u_ObjectColor;

void main()
{
    vec3 N = normalize(v_Normal);
    vec3 L = normalize(-u_DirLightDirection);
    vec3 V = normalize(u_ViewPos - v_WorldPos);
    vec3 H = normalize(V + L);

    // Ambient
    vec3 ambient = 0.15 * u_ObjectColor;

    // Diffuse (Lambertian)
    float diff = max(dot(N, L), 0.0);
    vec3 diffuse = diff * u_DirLightColor * u_ObjectColor;

    // Specular (Blinn-Phong for simplicity), only where the light reaches the surface
    float spec = diff > 0.0 ? pow(max(dot(N, H), 0.0), 32.0) : 0.0;
    vec3 specular = spec * u_DirLightColor * 0.3;

    vec3 color = ambient + diffuse + specular;
    FragColor = vec4(color, 1.0);
}
```

### Key Design Decisions

- **No `u_Model` uniform.** The model matrix comes from vertex attributes, not a uniform. This is the core of instancing -- each instance has its own transform without a separate uniform upload.
- **Normal matrix shortcut.** `mat3(instanceModel)` is only correct for uniform scaling (no shear). For non-uniform scaling you would need `transpose(inverse(mat3(instanceModel)))`, but computing that per-vertex is expensive. Uniform scaling is the common case for instanced objects.
- **Simplified lighting.** The instanced shader uses basic Blinn-Phong without textures, and it does not sample the shadow map. The cubes will cast shadows, but not receive them. This keeps the demo focused on the instancing technique itself.

> [!TIP]
> You can extend this shader to support per-instance colors by adding another attribute (e.g., `layout(location = 10) in vec3 aInstanceColor`) with its own `glVertexAttribDivisor(10, 1)` call. Just add another `Push<float>(3)` to the instance layout.

---

The view and projection matrices are two separate uniforms here. The position goes through three steps: instance matrix, view, projection.

---

## Step 4: InstanceCount on SceneObject

The scene needs to know which objects are instanced. A `SceneObject` gets a new field:

**Update `VizEngine/src/VizEngine/Core/SceneObject.h`:**

```diff
         std::shared_ptr<Texture> NormalTexturePtr;  // Optional normal map (Chapter 34)

+        // Instancing (Chapter 35)
+        int InstanceCount = 0;                       // 0 = normal draw, >0 = instanced draw
+
         // State
         bool Active = true;                          // Enable/disable rendering
```

`Scene::Render()` draws with `u_Model`, but the transforms of an instanced object are in its instance buffer. It would draw one copy at the wrong place. We use `Scene::Render()` for the shadow pass, so that copy would cast a shadow. Skip these objects:

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
             if (!obj.Active) continue;
             if (!obj.MeshPtr) continue;
+            if (obj.InstanceCount > 0) continue;  // Needs a shader that reads the instance buffer (Chapter 35)

             // Matrices
```

The cubes get their shadows in **Step 7**, with a depth shader that reads the instance buffer.

---

## Step 5: SetupInstancingDemo in the Sandbox

The demo creates a dedicated cube mesh, generates a 10x10 grid of transform matrices, uploads them to a VBO, and links that VBO to the mesh's VAO.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	}

+	// Create a grid of instanced cubes
+	void SetupInstancingDemo()
+	{
+		// Create a dedicated cube mesh for instancing (separate VAO from scene cubes)
+		m_InstancedCubeMesh = std::shared_ptr<VizEngine::Mesh>(VizEngine::Mesh::CreateCube().release());
+
+		// Generate a grid of instance transforms
+		const int gridSize = 10;
+		m_InstanceCount = gridSize * gridSize;
+		std::vector<glm::mat4> instanceMatrices(m_InstanceCount);
+
+		float spacing = 3.0f;
+		float offset = (gridSize - 1) * spacing * 0.5f;
+
+		int index = 0;
+		for (int z = 0; z < gridSize; z++)
+		{
+			for (int x = 0; x < gridSize; x++)
+			{
+				glm::mat4 model = glm::mat4(1.0f);
+				model = glm::translate(model, glm::vec3(
+					x * spacing - offset,
+					5.0f,   // Elevated above scene
+					z * spacing - offset
+				));
+				instanceMatrices[index++] = model;
+			}
+		}
+
+		// Create instance VBO with transform data
+		m_InstanceVBO = std::make_unique<VizEngine::VertexBuffer>(
+			instanceMatrices.data(),
+			static_cast<unsigned int>(m_InstanceCount * sizeof(glm::mat4))
+		);
+
+		// Setup instance attributes on the dedicated cube mesh's VAO
+		// mat4 = 4 x vec4 (locations 6, 7, 8, 9)
+		VizEngine::VertexBufferLayout instanceLayout;
+		instanceLayout.Push<float>(4);  // Column 0 (location 6)
+		instanceLayout.Push<float>(4);  // Column 1 (location 7)
+		instanceLayout.Push<float>(4);  // Column 2 (location 8)
+		instanceLayout.Push<float>(4);  // Column 3 (location 9)
+
+		m_InstancedCubeMesh->GetVertexArray().LinkInstanceBuffer(*m_InstanceVBO, instanceLayout, 6);
+
+		// Add instanced mesh to the scene so it renders through the main pipeline
+		auto& instancedObj = m_Scene.Add(m_InstancedCubeMesh, "Instanced Cubes");
+		instancedObj.InstanceCount = m_InstanceCount;
+		instancedObj.Color = glm::vec4(m_InstanceColor, 1.0f);
+		instancedObj.Active = m_ShowInstancingDemo;
+		m_InstancedSceneIndex = static_cast<int>(m_Scene.Size()) - 1;
+
+		VP_INFO("Instancing demo ready: {} instances ({}x{} grid)", m_InstanceCount, gridSize, gridSize);
+	}
+
 	glm::mat4 ComputeLightSpaceMatrix(const VizEngine::DirectionalLight& light)
 	{
...
 	std::shared_ptr<VizEngine::Mesh> m_SphereMesh;

+	// Chapter 35: Instancing
+	std::shared_ptr<VizEngine::Shader> m_InstancedShader;
+	std::shared_ptr<VizEngine::Mesh> m_InstancedCubeMesh;
+	std::unique_ptr<VizEngine::VertexBuffer> m_InstanceVBO;
+	int m_InstanceCount = 0;
+	int m_InstancedSceneIndex = -1;  // Index into m_Scene for the instanced object
+	bool m_ShowInstancingDemo = false;
+	glm::vec3 m_InstanceColor = glm::vec3(0.4f, 0.7f, 0.9f);  // Light blue
+
 	// Duck model assets (for spawning)
 	std::shared_ptr<VizEngine::Mesh> m_DuckMesh;
```

### Walkthrough

1. **Dedicated mesh.** A separate cube mesh is created because the instancing attributes become part of its VAO. The normal scene cubes keep a VAO without them.

2. **Transform generation.** A nested loop produces a flat grid of matrices. Each one starts as the identity matrix and is translated to a grid position. The grid is centered at the origin and elevated to `y = 5.0` so it floats above the scene's ground plane.

3. **VBO creation.** The `std::vector<glm::mat4>` is uploaded directly to a `VertexBuffer`. Since `glm::mat4` is 64 bytes of tightly-packed floats, the total upload is `100 * 64 = 6400 bytes`.

4. **Layout configuration.** Four `Push<float>(4)` calls describe the mat4 as four vec4 columns. The resulting stride is 64 bytes.

5. **LinkInstanceBuffer.** Starting at attribute index 6, this binds the instance VBO to the VAO and sets `glVertexAttribDivisor(attrib, 1)` on locations 6, 7, 8, and 9.

6. **Scene object.** The mesh becomes one entry in the scene, with its `InstanceCount`. The demo starts hidden. We remember the index of the entry in `m_InstancedSceneIndex`.

> [!IMPORTANT]
> The `startAttribIndex` of 6 must match the `layout(location = ...)` values in the instanced shader. Our mesh vertex format uses locations 0-5 (position, normal, color, texcoords, tangent, bitangent), so 6 is the first available slot.

Load the shader in `OnCreate()`, and call `SetupInstancingDemo()` at its end:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		m_ShadowDepthShader = std::make_shared<VizEngine::Shader>("resources/shaders/shadow_depth.shader");
 		m_OutlineShader = std::make_shared<VizEngine::Shader>("resources/shaders/outline.shader");
+		m_InstancedShader = std::make_shared<VizEngine::Shader>("resources/shaders/instanced.shader");
...
 			VP_INFO("Skybox ready!");
 		}
+
+		// =========================================================================
+		// Chapter 35: Instancing Demo Setup
+		// =========================================================================
+		SetupInstancingDemo();
 	}
```

---

## Step 6: Draw the Instanced Object

`RenderSceneObjects()` goes over all opaque objects. When it finds an instanced one, it must use the instanced shader and the new draw call. The two other helpers skip instanced objects:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	}

+	// Draw all instances of an object with one draw call
+	void RenderInstancedObject(VizEngine::SceneObject& obj, VizEngine::Renderer& renderer)
+	{
+		m_InstancedShader->Bind();
+		m_InstancedShader->SetMatrix4fv("u_View", m_Camera.GetViewMatrix());
+		m_InstancedShader->SetMatrix4fv("u_Projection", m_Camera.GetProjectionMatrix());
+		m_InstancedShader->SetVec3("u_ViewPos", m_Camera.GetPosition());
+		m_InstancedShader->SetVec3("u_DirLightDirection", m_Light.GetDirection());
+		m_InstancedShader->SetVec3("u_DirLightColor", m_Light.Diffuse);
+		m_InstancedShader->SetVec3("u_ObjectColor", glm::vec3(obj.Color));
+
+		renderer.DrawInstanced(
+			obj.MeshPtr->GetVertexArray(),
+			obj.MeshPtr->GetIndexBuffer(),
+			*m_InstancedShader,
+			obj.InstanceCount
+		);
+	}
+
 	// Draw all opaque objects with the lit shader
 	void RenderSceneObjects()
...
 		{
 			if (!obj.Active || !obj.MeshPtr) continue;
+			if (obj.InstanceCount > 0)
+			{
+				RenderInstancedObject(obj, renderer);
+				continue;
+			}
 			if (obj.Color.a < 1.0f) continue;  // Drawn by RenderTransparentObjects()
 			RenderSingleObject(obj, renderer);
...
 			auto& obj = m_Scene[i];
 			if (!obj.Active || !obj.MeshPtr) continue;
-			if (obj.Color.a < 1.0f)
+			if (obj.InstanceCount <= 0 && obj.Color.a < 1.0f)
 				transparentIndices.push_back(i);
 		}
...
 		auto& obj = m_Scene[static_cast<size_t>(m_SelectedObject)];
 		if (!obj.Active || !obj.MeshPtr) return;
+
+		// Instanced objects get no outline: their transforms are in the instance buffer, not in u_Model
+		if (obj.InstanceCount > 0) return;

 		// Pass 1: Fill stencil buffer only. The object is already on screen, so color and depth stay untouched
```

Both color passes call `RenderSceneObjects()`, so the cubes also appear in the offscreen preview. `OnRender()` does not change.

### Controls

`OnUpdate()` copies the UI state to the scene object. The controls go into the **OpenGL Essentials** panel:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			if (obj.Name == "Ground" || obj.Name == "Glass Pane") continue;
 			obj.ObjectTransform.Rotation.y += m_RotationSpeed * deltaTime;
+		}
+
+		// =========================================================================
+		// Sync the instancing controls to the scene object
+		// =========================================================================
+		if (m_InstancedSceneIndex >= 0 && m_InstancedSceneIndex < static_cast<int>(m_Scene.Size()))
+		{
+			auto& instancedObj = m_Scene[static_cast<size_t>(m_InstancedSceneIndex)];
+			instancedObj.Active = m_ShowInstancingDemo;
+			instancedObj.Color = glm::vec4(m_InstanceColor, 1.0f);
 		}
 	}
...
 		{
 			uiManager.Checkbox("Enable Normal Maps", &m_EnableNormalMaps);
+		}
+
+		// No section after the instanced object was deleted
+		if (m_InstancedSceneIndex >= 0 && uiManager.CollapsingHeader("Instancing (Ch 35)"))
+		{
+			uiManager.Checkbox("Show Instancing Demo", &m_ShowInstancingDemo);
+			uiManager.ColorEdit3("Instance Color", &m_InstanceColor.x);
+			if (m_ShowInstancingDemo)
+			{
+				uiManager.Text("Instances: %d cubes", m_InstanceCount);
+				uiManager.Text("Drawn in 1 draw call");
+			}
 		}
```

`m_InstancedSceneIndex` is a position in the scene list. When we delete an object before it, all later objects move down by one. The **Delete Object** button must correct the index:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			{
 				m_Scene.Remove(static_cast<size_t>(m_SelectedObject));
+
+				// Objects after the removed one moved down by one, so keep our stored index on the same object
+				if (m_InstancedSceneIndex == m_SelectedObject)
+					m_InstancedSceneIndex = -1;
+				else if (m_InstancedSceneIndex > m_SelectedObject)
+					m_InstancedSceneIndex--;
+
 				m_SelectedObject = std::min(m_SelectedObject, static_cast<int>(m_Scene.Size()) - 1);
 				if (m_SelectedObject < 0) m_SelectedObject = 0;
```

> [!NOTE]
> Most controls in **Scene Objects** do nothing for **Instanced Cubes**. The instanced shader does not read **Position**, **Rotation**, **Scale** and **Roughness**. `OnUpdate()` overwrites **Active** and **Color** in every frame, so use **Show Instancing Demo** and **Instance Color** instead. **Delete Object** works, and the **Instancing** section disappears with the object. The object also gets no outline when you select it.

### What Happens on the GPU

1. The vertex shader runs up to `indexCount * 100` times (for every vertex of every instance).
2. All vertices of instance `i` read the same four columns: attributes 6-9 come from entry `i` of the instance buffer. This is the effect of `glVertexAttribDivisor(attrib, 1)`.
3. Each vertex is transformed by its instance's model matrix, then by the shared view and projection matrices.
4. The fragment shader applies basic Blinn-Phong lighting using the same `u_ObjectColor` for all instances.

---

## Step 7: Instanced Shadows

The cubes are in the picture now, but they float above the floor without shadows. `Scene::Render()` skips them, so the shadow map does not contain them.

`shadow_depth.shader` (**Chapter 29**) reads the model matrix from the `u_Model` uniform, one per draw. The instanced cubes need a second depth shader that reads it from the instance buffer.

### The Shader

**Create `VizEngine/src/resources/shaders/shadow_depth_instanced.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 35: shadow_depth.shader for instanced draws
layout(location = 0) in vec4 aPos;

// Per-instance model matrix, same locations as instanced.shader
layout(location = 6) in vec4 aInstanceModel0;
layout(location = 7) in vec4 aInstanceModel1;
layout(location = 8) in vec4 aInstanceModel2;
layout(location = 9) in vec4 aInstanceModel3;

uniform mat4 u_LightSpaceMatrix;  // Light's projection * view

void main()
{
    mat4 instanceModel = mat4(
        aInstanceModel0,
        aInstanceModel1,
        aInstanceModel2,
        aInstanceModel3
    );

    gl_Position = u_LightSpaceMatrix * instanceModel * aPos;
}


#shader fragment
#version 460 core

void main()
{
    // Depth is written automatically, no color output needed
}
```

It uses the same attribute locations as `instanced.shader`, so `LinkInstanceBuffer` needs no change.

> [!NOTE]
> `instanced.shader` ignores the `ObjectTransform` of the object, so the shadow shader does too. If you add `u_Model` to one, add it to both, or the shadows will drift away from the cubes.

### Depth Clamping

The camera of the light stands 15 units from the origin (**Chapter 29**). Until now, all objects were close to the origin, far away from its near plane. The grid is wider: its outer cubes are 13.5 units from the center on each axis. With our light direction, the nearest corner is just in front of the near plane. When the light is lower, some cubes on its side of the grid are behind that plane. OpenGL clips them, and their shadows disappear.

A shadow map does not need the exact depth of such a cube. It only has to be nearer to the light than everything below it. With `GL_DEPTH_CLAMP`, OpenGL does not clip at the near and far planes. It moves the depth to the nearest or farthest value instead. The Sandbox cannot call `glEnable()` itself, so the `Renderer` gets two more methods, next to the polygon offset:

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.h`:**

```diff
         void EnablePolygonOffset(float factor, float units);
         void DisablePolygonOffset();
+        void EnableDepthClamp();   // Chapter 35: Keep geometry outside the near and far planes
+        void DisableDepthClamp();

         // =====================================================================
```

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.cpp`:**

```diff
         glDisable(GL_POLYGON_OFFSET_FILL);
     }

+    void Renderer::EnableDepthClamp()
+    {
+        glEnable(GL_DEPTH_CLAMP);
+    }
+
+    void Renderer::DisableDepthClamp()
+    {
+        glDisable(GL_DEPTH_CLAMP);
+    }
+
     // =========================================================================
```

### The Shadow Pass

Load the shader next to the other instanced shader, and draw the cubes after `m_Scene.Render()`:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		m_InstancedShader = std::make_shared<VizEngine::Shader>("resources/shaders/instanced.shader");
+		m_InstancedShadowDepthShader = std::make_shared<VizEngine::Shader>("resources/shaders/shadow_depth_instanced.shader");
...
 		renderer.EnablePolygonOffset(2.0f, 4.0f);  // Factor, units

+		// Casters behind the light's near plane move onto it instead of being clipped
+		renderer.EnableDepthClamp();
+
 		// Render scene geometry (only need depth, no lighting)
 		m_ShadowDepthShader->Bind();
 		m_ShadowDepthShader->SetMatrix4fv("u_LightSpaceMatrix", m_LightSpaceMatrix);
 		m_Scene.Render(renderer, *m_ShadowDepthShader, m_Camera);

+		// Instanced objects: model matrices come from vertex attributes, not u_Model
+		m_InstancedShadowDepthShader->Bind();
+		m_InstancedShadowDepthShader->SetMatrix4fv("u_LightSpaceMatrix", m_LightSpaceMatrix);
+		for (auto& obj : m_Scene)
+		{
+			if (!obj.Active || !obj.MeshPtr) continue;
+			if (obj.InstanceCount <= 0) continue;
+
+			renderer.DrawInstanced(
+				obj.MeshPtr->GetVertexArray(),
+				obj.MeshPtr->GetIndexBuffer(),
+				*m_InstancedShadowDepthShader,
+				obj.InstanceCount
+			);
+		}
+
 		// Every later pass needs unshifted depth
+		renderer.DisableDepthClamp();
 		renderer.DisablePolygonOffset();
...
 	std::shared_ptr<VizEngine::Shader> m_InstancedShader;
+	std::shared_ptr<VizEngine::Shader> m_InstancedShadowDepthShader;
 	std::shared_ptr<VizEngine::Mesh> m_InstancedCubeMesh;
```

The loop runs before `DisablePolygonOffset()`, so the cubes get the same depth bias as all other casters. The main pass and the shadow pass now each draw the grid with one call.

---

## Step 8: Build and Run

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

1. The scene looks the same as before. The list in **Scene Objects** has a new entry, **Instanced Cubes**.
2. Open **OpenGL Essentials**, then **Instancing (Ch 35)**, and turn on **Show Instancing Demo**. A grid of 10x10 light blue cubes appears above the scene, and a grid of shadows on the marble.
3. Change **Instance Color**. All cubes change together.
4. Delete the pyramid in **Scene Objects**. The grid stays visible and the checkbox still works.
5. Press **F3**. The preview of the shadow map shows the cubes too.

![Ten rows of ten light blue cubes float above the marble floor with the cube, the duck and the pyramid. The floor has a grid of shadows](../images/35-instancing.png)

This is the grid from above and from the side, with **Show Instancing Demo** on. All 100 cubes come from one draw call, and their shadows from one more. **Enable Outlines** is off here, so that the outline of the ground does not cross the picture.

The shadows are easier to judge from below the grid:

| Before Step 7 | With instanced shadows |
|---|---|
| ![Light blue cubes float above the scene, and the marble floor below has no shadows from them](../images/35-shadows-before.png) | ![The same view: every cube above the floor now has a shadow on the marble](../images/35-shadows-after.png) |

Without the shadows, it is hard to say how high the cubes are. With them, each cube has its place above the floor.

Now test the depth clamping. Set **Direction** in the **Lighting** panel to -1.00, -0.50, 0.50. The light is low, and the shadows are long. Look at the floor from above, from the side of the sphere and the pyramid. Then comment out `renderer.EnableDepthClamp()`, build again and set the same direction. Several shadows on this side of the floor are gone: their cubes are behind the near plane of the light. Put the line back when you are done.

Cubes near the corners of the grid may still cast no shadow. The light's orthographic box only reaches 15 units to each side, and depth clamping does not help there. It covers the near and far planes, not the sides.

RenderDoc (**Chapter 12**) proves that it is one call:

![RenderDoc with the call glDrawElementsInstanced(36, 100) selected. The picture beside it shows all blue cubes](../images/35-instanced-call.png)

The selected line is `glDrawElementsInstanced(36, 100)`: 36 indices for one cube, 100 times. All cubes appear with this one event. The lines above it draw the ground, the pyramid, the cube, the duck and the sphere, with one call for each. The sky is still missing, because the skybox comes next. **Colour Pass #1** has the same calls for the small offscreen preview, and **Depth-only Pass #1** draws the cubes into the shadow map with one instanced call as well. Your own recording also shows the draw calls of the ImGui panels. They are hidden in this picture.

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| One scrambled, stretched shape instead of a grid | `glVertexAttribDivisor` not set (divisor = 0), so every vertex reads a different matrix | Ensure `LinkInstanceBuffer` calls `glVertexAttribDivisor(attrib, 1)` for each of the 4 mat4 columns |
| Instances appear garbled/stretched | Attribute locations in shader do not match `startAttribIndex` | Verify shader `layout(location = 6..9)` matches the `startAttribIndex` of 6 passed to `LinkInstanceBuffer` |
| Cubes missing or garbage geometry | Instance VBO not bound when setting up attributes | `LinkInstanceBuffer` must call `instanceBuffer.Bind()` before `glVertexAttribPointer` |
| Crash or no rendering | Wrong buffer size | Ensure VBO size is `instanceCount * sizeof(glm::mat4)`, not `instanceCount * sizeof(float)` |
| Normal matrix wrong for some instances | Non-uniform scale on instance transforms | Use `transpose(inverse(mat3(instanceModel)))` in the shader instead of `mat3(instanceModel)` |
| Cubes cast no shadows | The shadow pass draws only `m_Scene.Render()`, which skips instanced objects | Draw them with `m_InstancedShadowDepthShader` before `m_ShadowMapFramebuffer->Unbind()` |
| Some shadows disappear when the light is low | Cubes behind the light's near plane are clipped | Call `EnableDepthClamp()` in the shadow pass |
| Scene cubes break after adding instancing | Instance attributes bound to shared VAO | Create a **dedicated** mesh for instancing so its VAO is separate from scene objects |

---

## Best Practices

| Guideline | Detail |
|-----------|--------|
| **Use instancing for 50+ identical objects** | Below ~50 objects, the overhead of setting up the instance buffer may not pay off versus a simple loop. Profile your specific case. |
| **Prefer static instance buffers** | If transforms do not change, create the VBO once with `GL_STATIC_DRAW`. For dynamic instances (particles, crowds), use `GL_DYNAMIC_DRAW` and `glBufferSubData`. |
| **Keep per-instance data minimal** | A mat4 (64 bytes) per instance is standard. Adding color (12 bytes) is fine. Avoid putting entire material descriptions per instance. |
| **Batch by mesh and material** | Instancing only works for objects sharing the same mesh and shader. Group objects by mesh type, then issue one instanced call per group. |
| **Consider frustum culling the instance buffer** | For very large instance counts (10,000+), rebuild or filter the instance buffer each frame to exclude off-screen instances. |
| **Attribute location planning** | Reserve a block of locations (e.g., 6-9) for instance data. Document this in your vertex format so future shaders do not collide. |

> [!TIP]
> For truly massive instance counts (100,000+), consider `glMultiDrawElementsIndirect` which batches multiple instanced draws into a single GPU command. That is beyond the scope of this chapter but builds directly on the concepts here.

---

## Milestone

**Part X: OpenGL Essentials -- Complete.**

Across Chapters 32-35 you have built:

| Chapter | Feature | Key OpenGL Concept |
|---------|---------|-------------------|
| 32 | Depth & Stencil Testing | `glStencilFunc`, `glStencilOp`, `glDepthFunc` |
| 33 | Blending & Transparency | `glBlendFunc`, back-to-front sorting |
| 34 | Normal Mapping | Tangent space, TBN matrix |
| **35** | **Instancing** | **`glDrawElementsInstanced`, `glVertexAttribDivisor`** |

You now have a solid command of the essential OpenGL techniques that sit between basic rendering and advanced effects. The engine can render lit scenes with shadows, outlines, transparency, surface detail, and efficiently batched geometry.

---

## What's Next

With OpenGL Essentials complete, we move into **Part XI: Physically Based Rendering**. In **Chapter 36: PBR Theory**, you will learn the physics behind the Cook-Torrance BRDF, the split-sum approximation, and how energy conservation produces realistic materials under any lighting condition.

> **Previous:** [Chapter 34: Normal Mapping](34_NormalMapping.md) | **Next:** [Chapter 36: PBR Theory](36_PBRTheory.md)
