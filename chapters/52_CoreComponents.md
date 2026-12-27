\newpage

# Chapter 52: Core Components

In **Chapter 51**, the scene moved into a registry, but its objects stayed as they were: one large struct that holds everything. In this chapter we take it apart. An entity is built from small components, and the lights and the camera become entities as well. At the end, a lamp hovers over the floor and lights what it passes, without any code that was written for a hovering lamp.

---

## Introduction

Run the Sandbox, select the sphere and switch **Hover** on. It rises and falls. Now try to do the same with a light.

You cannot. The four point lights are not in the list, because they are two arrays in `SandboxApp`. The camera is a member next to them. `Hover` works on entities, and only what has a `SceneObject` is an entity.

We could give each light a `SceneObject`. But that is 232 bytes about meshes, textures and instancing, for something that is only a position and a color. And the renderer would try to draw it.

So the problem is not the storage any more. It is the size of the pieces. `SceneObject` says that a position, a mesh and a material always belong together:

```cpp
struct SceneObject
{
    std::shared_ptr<Mesh> MeshPtr;
    Transform ObjectTransform;
    glm::vec4 Color;
    // ... twelve more fields for the material
    int InstanceCount;
    bool Active;
    std::string Name;
};
```

**This chapter's solution** is to make each of these parts a component:

- **An entity has only the parts that it needs.** A light has a position, but no mesh. The sun has a direction, but no position.
- **A system asks only for the parts that it uses.** `Hover` changes a position, so it works on everything that has one.

---

## What We're Building

| Class / File | Description |
|---|---|
| **Components.h** | `Name`, `MeshRenderer`, `Instances`, `CameraLens` and `Disabled`. |
| **Material** update | Gets the functions for alpha from `SceneObject`. |
| **SceneObject** | Deleted. |
| **Scene** update | Creates entities from components, switches them on and off, and builds a `Camera` from an entity. |
| All passes and render paths update | Views of `Transform` and `MeshRenderer`. |
| **PointLight** update | Loses its position. The `Transform` has it. |
| **LightManager** update | Collects the lights of the scene. |
| **SandboxApp** update | Sun, lights and camera are entities. The panel shows the components that an entity has. A lamp. |

---

## Background

### What is a good component?

These are the entities of the finished Sandbox, with their components:

| Entity | Transform | MeshRenderer | PointLight | Others |
|---|---|---|---|---|
| Ground | yes | yes | | |
| Sphere | yes | yes | | `Spin` |
| Instanced Cubes | | yes | | `Instances` |
| Light 1 to Light 4 | yes | | yes | |
| Sun | | | | `DirectionalLight` |
| Camera | yes | | | `CameraLens` |
| Lamp | yes | yes | yes | `Hover` |

No row is a special type. The last one is the interesting one: it is an object and a light at the same time.

How do you decide where to cut? Two questions help:

- **Does something use one part without the other?** The shadow pass needs a mesh and a position, but no light. A light needs a position, but no mesh. So the position is a component of its own.
- **Are two parts useless alone?** A mesh without a material cannot be drawn, and a material without a mesh cannot be seen. We keep both in `MeshRenderer`.

### Each fact in one place

`PointLight` has a field `Position`, and `Camera` stores one too. If their entities also get a `Transform`, there are two positions. Which one counts? Someone will change the wrong one, and nothing will happen.

So we remove the second place. `PointLight` loses its field. The `Camera` class stays, but we do not store one: we build it for each frame from the components.

The sun is the opposite case. Its light comes from so far away that its position makes no difference. It gets no `Transform`, because every value in it would do nothing.

---

## Step 1: The Components

**Create `VizEngine/src/VizEngine/Core/Components.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Components.h
// Chapter 52: Core Components — the parts that SceneObject was made of. Transform is one too, in its own file.

#pragma once

#include "VizEngine/Core/Material.h"
#include "VizEngine/Core/Mesh.h"
#include "VizEngine/OpenGL/VertexBuffer.h"
#include <memory>
#include <string>

namespace VizEngine
{
	// Display name. The object list of the Sandbox shows the entities that have one
	struct Name
	{
		std::string Value;
	};

	// Draws a mesh at the Transform of the entity
	struct MeshRenderer
	{
		std::shared_ptr<Mesh> MeshPtr;  // Shared - many entities can use the same mesh
		Material Surface = {};          // A copy of its own, so a change affects only this entity
	};

	// Draws the mesh of the MeshRenderer once per matrix in the buffer (Chapter 35).
	// The buffer must be linked to that mesh. A Transform has no effect on the instances
	struct Instances
	{
		int Count = 0;
		std::shared_ptr<VertexBuffer> Matrices;
	};

	// Without data: it only matters whether an entity has it.
	// The renderer leaves out meshes that are disabled
	struct Disabled {};
}
```

**`Material`** is the struct from **Chapter 20** that the model loader fills. It has every field of `SceneObject` that describes the surface, so we do not need our own copies. It sits in the component as a value. If you make one cube red, the others keep their color.

**`Surface`** and not `Material`: GCC does not accept a member that has the same name as its type. The `= {}` is there because we often create a `MeshRenderer` from a mesh alone. Without it, GCC warns that a value is missing.

**`Instances`** holds the buffer as well as the count. Until now, the buffer was a member of the Sandbox. If you deleted the instanced cubes, the buffer stayed until the program ended. Now it goes with the entity.

**`Disabled`** has no data. The fact that an entity has it is the information. A `bool Active` in `MeshRenderer` would do the same for meshes, but then `PointLight` needs one too, and so does the next component. This one works for all of them.

We do not call the struct `NameComponent`, or `MeshRendererComponent`. They are plain structs like `Spin` and `Hover`.

`SceneObject` also has three functions from **Chapter 42c**: `BindAlpha()`, `IsTransparent()` and `GetCutoff()`. They only read the material, so they belong there.

**Update `VizEngine/src/VizEngine/Core/Material.h`:**

```diff
 namespace VizEngine
 {
+    class Shader;
+
...
         Material(const glm::vec4& baseColor, float metallic, float roughness)
             : BaseColor(baseColor), Metallic(metallic), Roughness(roughness) {}
+
+        // Upload what decides about the shape: opacity, cutoff and the texture with the alpha channel.
+        // For the passes that need no other part of the material
+        void BindAlpha(Shader& shader) const;
+
+        // Blended over the picture, after all opaque objects. An alpha below 1 is enough,
+        // except for a mask, where it only moves the cutoff
+        bool IsTransparent() const
+        {
+            return Alpha == AlphaMode::Blend || (Alpha == AlphaMode::Opaque && BaseColor.a < 1.0f);
+        }
+
+        // Opacity below which there is no surface. 0 = keep everything
+        float GetCutoff() const { return Alpha == AlphaMode::Mask ? AlphaCutoff : 0.0f; }
     };
 
 }  // namespace VizEngine
```

**Create `VizEngine/src/VizEngine/Core/Material.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Material.cpp

#include "VizEngine/Core/Material.h"
#include "VizEngine/OpenGL/Commons.h"
#include "VizEngine/OpenGL/Shader.h"

namespace VizEngine
{
    void Material::BindAlpha(Shader& shader) const
    {
        shader.SetFloat("u_Alpha", BaseColor.a);
        shader.SetFloat("u_AlphaCutoff", GetCutoff());
        shader.SetBool("u_UseAlbedoTexture", BaseColorTexture != nullptr);
        if (BaseColorTexture)
            BaseColorTexture->Bind(TextureSlots::Albedo);
    }
}
```

The two build files need the new files:

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/SceneObject.cpp
+    src/VizEngine/Core/Material.cpp
...
     src/VizEngine/Core/Camera.h
     src/VizEngine/Core/Scene.h
     src/VizEngine/Core/SceneObject.h
+    src/VizEngine/Core/Components.h
     src/VizEngine/Core/Light.h
     src/VizEngine/Core/Model.h
     src/VizEngine/Core/Material.h
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 // Core types
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/Core/Transform.h"
+#include "VizEngine/Core/Components.h"
 #include "VizEngine/Core/Scene.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Light.h"
```

Build and run. The picture is the same as before.

---

## Step 2: A Scene of Components

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Scene.h
 // Chapter 51: ECS with EnTT — an entt::registry replaces the vector, handles replace indices.
+// Chapter 52: Core Components — entities are built from small components.
 
 #pragma once
 
 #include "VizEngine/Core.h"
-#include "SceneObject.h"
+#include "Components.h"
+#include "Transform.h"
 #include <entt/entity/registry.hpp>
...
     /**
      * Scene owns the entities of the scene and their components (Chapter 51).
      *
-     * An entity is only a number. Everything the renderer draws has a SceneObject component,
-     * and an application can add components of its own.
+     * An entity is only a number. Its components decide what it is: a Transform and a MeshRenderer
+     * make an object that the renderer draws (Chapter 52).
+     * An application can add components of its own.
      */
     class VizEngine_API Scene
     {
...
         Scene(Scene&&) noexcept = default;
         Scene& operator=(Scene&&) noexcept = default;
 
-        // Add an entity with a SceneObject. The handle stays correct when other entities are removed
+        // Create an entity that has only a Name. Add the components it needs (Chapter 52)
+        entt::entity Create(const std::string& name);
+
+        // Add an entity with a Transform and a MeshRenderer. The handle stays correct when other entities are removed
         entt::entity Add(std::shared_ptr<Mesh> mesh, const std::string& name = "Object");
 
         // Remove an entity with all its components. Does nothing if it is already gone
         void Remove(entt::entity entity);
         void Clear();
 
+        // Switch an entity on or off by removing or adding Disabled (Chapter 52)
+        void SetEnabled(entt::entity entity, bool enabled);
+        bool IsEnabled(entt::entity entity) const { return !m_Registry.all_of<Disabled>(entity); }
+
         // All entities and their components, for views, get(), emplace() and so on
         entt::registry& GetRegistry() { return m_Registry; }
         const entt::registry& GetRegistry() const { return m_Registry; }
 
-        // Number of entities with a SceneObject
-        size_t Size() const { return m_Registry.view<const SceneObject>().size(); }
 
     private:
```

**`Create()`** makes an entity that has only a name. We need it for everything that is not a mesh. **`Add()`** stays, because most entities are still objects.

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
 
 namespace VizEngine
 {
-    entt::entity Scene::Add(std::shared_ptr<Mesh> mesh, const std::string& name)
+    entt::entity Scene::Create(const std::string& name)
     {
         const entt::entity entity = m_Registry.create();
-        auto& obj = m_Registry.emplace<SceneObject>(entity);
-        obj.MeshPtr = mesh;
-        obj.Name = name;
+        m_Registry.emplace<Name>(entity, name);
+        return entity;
+    }
+
+    entt::entity Scene::Add(std::shared_ptr<Mesh> mesh, const std::string& name)
+    {
+        const entt::entity entity = Create(name);
+        m_Registry.emplace<Transform>(entity);
+        m_Registry.emplace<MeshRenderer>(entity, mesh);
         return entity;
     }
 
...
             m_Registry.destroy(entity);
     }
 
+    void Scene::SetEnabled(entt::entity entity, bool enabled)
+    {
+        // Both calls are fine if the entity is already in that state. emplace() would not be
+        if (enabled)
+            m_Registry.remove<Disabled>(entity);
+        else
+            m_Registry.emplace_or_replace<Disabled>(entity);
+    }
+
     void Scene::Clear()
     {
         // Not m_Registry = {}: a new registry would count from the start, and old handles would seem valid again
```

**`emplace<MeshRenderer>(entity, mesh)`** has an argument after the entity. Such arguments fill the fields of the new component in order. Here, `mesh` becomes `MeshPtr`, and `Surface` keeps its default.

**`SetEnabled()`** uses `emplace_or_replace()`. With `emplace()`, a second call would stop the program with an assertion, because the entity already has the component. `remove()` has no such problem: it does nothing if there is nothing to remove.

The project does not build now, because the passes still ask for `SceneObject`. The engine builds again after Step 3, and the Sandbox after Step 4.

---

## Step 3: The Render Passes

All passes change in the same way. The first loop asks for `Transform` and `MeshRenderer` without `Instances`. The second one asks for `MeshRenderer` and `Instances`.

Every view in this step has something new:

```cpp
view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>)
```

**Two components** between the angle brackets mean that an entity must have both. EnTT goes through the shorter of the two lists and looks up the other component.

**`entt::exclude`** lists components that an entity must not have. Two of the three checks in the old loop have become part of the question. The one that is left checks a pointer inside a component, which a view cannot see.

> [!IMPORTANT]
> A view does not know that `Disabled` is special. If you forget to exclude it, your loop also draws the objects that are switched off, and no message tells you.

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.cpp`:**

```diff
 #include "VizEngine/OpenGL/Texture.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/Core/Scene.h"
-#include "VizEngine/Core/SceneObject.h"
 #include "VizEngine/Core/Light.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Log.h"
...
 		m_ShadowDepthShader->SetMatrix4fv("u_LightSpaceMatrix", lightSpaceMatrix);
 
 		// Regular objects: one u_Model per draw
-		for (auto [entity, obj] : scene.GetRegistry().view<SceneObject>().each())
+		for (auto [entity, transform, object] :
+			scene.GetRegistry().view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
 		{
-			if (!obj.Active || !obj.MeshPtr) continue;
-			if (obj.InstanceCount > 0) continue;
+			if (!object.MeshPtr) continue;
 
-			glm::mat4 model = obj.ObjectTransform.GetModelMatrix();
+			glm::mat4 model = transform.GetModelMatrix();
 			m_ShadowDepthShader->SetMatrix4fv("u_Model", model);
 
 			// Depth is all or nothing, so a blended surface casts a shadow from half opacity on (Chapter 42c)
-			obj.BindAlpha(*m_ShadowDepthShader);
-			if (obj.IsTransparent())
+			object.Surface.BindAlpha(*m_ShadowDepthShader);
+			if (object.Surface.IsTransparent())
 				m_ShadowDepthShader->SetFloat("u_AlphaCutoff", 0.5f);
 
-			obj.MeshPtr->Bind();
-			renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), *m_ShadowDepthShader);
+			object.MeshPtr->Bind();
+			renderer.Draw(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(), *m_ShadowDepthShader);
 		}
 
 		// Instanced objects (Chapter 35): model matrices come from vertex attributes, not u_Model
...
 			m_InstancedShadowDepthShader->Bind();
 			m_InstancedShadowDepthShader->SetMatrix4fv("u_LightSpaceMatrix", lightSpaceMatrix);
 
-			for (auto [entity, obj] : scene.GetRegistry().view<SceneObject>().each())
+			for (auto [entity, object, instances] :
+				scene.GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Disabled>).each())
 			{
-				if (!obj.Active || !obj.MeshPtr) continue;
-				if (obj.InstanceCount <= 0) continue;
+				if (!object.MeshPtr) continue;
 
-				obj.MeshPtr->Bind();
+				object.MeshPtr->Bind();
 				renderer.DrawInstanced(
-					obj.MeshPtr->GetVertexArray(),
-					obj.MeshPtr->GetIndexBuffer(),
+					object.MeshPtr->GetVertexArray(),
+					object.MeshPtr->GetIndexBuffer(),
 					*m_InstancedShadowDepthShader,
-					obj.InstanceCount
+					instances.Count
 				);
 			}
 		}
```

Why does the first view exclude `Instances`? The instanced cubes have no `Transform`, so the view would not find them anyway. But nothing stops you from giving them one, and then they would be drawn twice.

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.cpp`:**

```diff
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Scene.h"
-#include "VizEngine/Core/SceneObject.h"
 #include "VizEngine/Log.h"
 
 #include <glad/glad.h>
...
 		m_Shader->SetMatrix4fv("u_Projection", projection);
 
 		// Transparent objects are left out: they would hide the opaque objects behind them
-		for (auto [entity, obj] : scene.GetRegistry().view<SceneObject>().each())
+		for (auto [entity, transform, object] :
+			scene.GetRegistry().view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
 		{
-			if (!obj.Active || !obj.MeshPtr) continue;
-			if (obj.InstanceCount > 0 || obj.IsTransparent()) continue;
+			if (!object.MeshPtr || object.Surface.IsTransparent()) continue;
 
-			const glm::mat4 model = obj.ObjectTransform.GetModelMatrix();
+			const glm::mat4 model = transform.GetModelMatrix();
 			m_Shader->SetMatrix4fv("u_Model", model);
 			m_Shader->SetMatrix3fv("u_NormalMatrix", glm::transpose(glm::inverse(glm::mat3(model))));
 
-			m_Shader->SetBool("u_UseNormalMap", obj.NormalTexturePtr != nullptr);
-			if (obj.NormalTexturePtr)
-				obj.NormalTexturePtr->Bind(TextureSlots::Normal);
+			m_Shader->SetBool("u_UseNormalMap", object.Surface.NormalTexture != nullptr);
+			if (object.Surface.NormalTexture)
+				object.Surface.NormalTexture->Bind(TextureSlots::Normal);
 
 			// The main pass draws the same fragments and faces (Chapter 42c)
-			obj.BindAlpha(*m_Shader);
-			obj.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
+			object.Surface.BindAlpha(*m_Shader);
+			object.Surface.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
 
-			obj.MeshPtr->Bind();
-			renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), *m_Shader);
+			object.MeshPtr->Bind();
+			renderer.Draw(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(), *m_Shader);
 		}
 		renderer.DisableFaceCulling();
 
 		if (drawInstanced)
...
 			m_InstancedShader->SetMatrix4fv("u_View", view);
 			m_InstancedShader->SetMatrix4fv("u_Projection", projection);
 
-			for (auto [entity, obj] : scene.GetRegistry().view<SceneObject>().each())
+			for (auto [entity, object, instances] :
+				scene.GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Disabled>).each())
 			{
-				if (!obj.Active || !obj.MeshPtr) continue;
-				if (obj.InstanceCount <= 0) continue;
+				if (!object.MeshPtr) continue;
 
-				obj.MeshPtr->Bind();
+				object.MeshPtr->Bind();
 				renderer.DrawInstanced(
-					obj.MeshPtr->GetVertexArray(),
-					obj.MeshPtr->GetIndexBuffer(),
+					object.MeshPtr->GetVertexArray(),
+					object.MeshPtr->GetIndexBuffer(),
 					*m_InstancedShader,
-					obj.InstanceCount
+					instances.Count
 				);
 			}
 		}
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Scene.h"
-#include "VizEngine/Core/SceneObject.h"
 #include "VizEngine/Log.h"
 
 #include "imgui.h"
...
 				texture->Bind(slot);
 		};
 
-		for (auto [entity, obj] : scene.GetRegistry().view<SceneObject>().each())
+		for (auto [entity, transform, object] :
+			scene.GetRegistry().view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
 		{
-			if (!obj.Active || !obj.MeshPtr) continue;
-			if (obj.InstanceCount > 0 || obj.IsTransparent()) continue;
+			const Material& material = object.Surface;
+			if (!object.MeshPtr || material.IsTransparent()) continue;
 
 			// Same limits as PBRMaterial
-			shader.SetVec3("u_Albedo", glm::vec3(obj.Color));
-			shader.SetFloat("u_Metallic", glm::clamp(obj.Metallic, 0.0f, 1.0f));
-			shader.SetFloat("u_Roughness", glm::clamp(obj.Roughness, 0.05f, 1.0f));
-			shader.SetFloat("u_AO", glm::clamp(obj.AO, 0.0f, 1.0f));
-			shader.SetVec3("u_EmissiveFactor", glm::max(obj.EmissiveFactor, glm::vec3(0.0f)));
-
-			obj.BindAlpha(shader);  // Also binds the albedo texture (Chapter 42c)
-			bindMap("u_UseNormalMap", obj.NormalTexturePtr, TextureSlots::Normal);
-			bindMap("u_UseMetallicRoughnessTexture", obj.MetallicRoughnessTexturePtr, TextureSlots::MetallicRoughness);
-			bindMap("u_UseAOTexture", obj.OcclusionTexturePtr, TextureSlots::AO);
-			bindMap("u_UseEmissiveTexture", obj.EmissiveTexturePtr, TextureSlots::Emissive);
-
-			const glm::mat4 model = obj.ObjectTransform.GetModelMatrix();
+			shader.SetVec3("u_Albedo", glm::vec3(material.BaseColor));
+			shader.SetFloat("u_Metallic", glm::clamp(material.Metallic, 0.0f, 1.0f));
+			shader.SetFloat("u_Roughness", glm::clamp(material.Roughness, 0.05f, 1.0f));
+			shader.SetFloat("u_AO", glm::clamp(material.AO, 0.0f, 1.0f));
+			shader.SetVec3("u_EmissiveFactor", glm::max(material.EmissiveFactor, glm::vec3(0.0f)));
+
+			material.BindAlpha(shader);  // Also binds the albedo texture (Chapter 42c)
+			bindMap("u_UseNormalMap", material.NormalTexture, TextureSlots::Normal);
+			bindMap("u_UseMetallicRoughnessTexture", material.MetallicRoughnessTexture, TextureSlots::MetallicRoughness);
+			bindMap("u_UseAOTexture", material.OcclusionTexture, TextureSlots::AO);
+			bindMap("u_UseEmissiveTexture", material.EmissiveTexture, TextureSlots::Emissive);
+
+			const glm::mat4 model = transform.GetModelMatrix();
 			shader.SetMatrix4fv("u_Model", model);
 			shader.SetMatrix3fv("u_NormalMatrix", glm::transpose(glm::inverse(glm::mat3(model))));
 
-			obj.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
-			obj.MeshPtr->Bind();
-			renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), shader);
+			material.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
+			object.MeshPtr->Bind();
+			renderer.Draw(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(), shader);
 		}
 		renderer.DisableFaceCulling();
 
 		// Without an instanced shader nobody draws their color, so they must not leave depth either
...
 		m_GeometryInstancedShader->SetMatrix4fv("u_View", view);
 		m_GeometryInstancedShader->SetMatrix4fv("u_Projection", projection);
 
-		for (auto [entity, obj] : scene.GetRegistry().view<SceneObject>().each())
+		for (auto [entity, object, instances] :
+			scene.GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Disabled>).each())
 		{
-			if (!obj.Active || !obj.MeshPtr || obj.InstanceCount <= 0) continue;
+			if (!object.MeshPtr) continue;
 
-			obj.MeshPtr->Bind();
-			renderer.DrawInstanced(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(),
-				*m_GeometryInstancedShader, obj.InstanceCount);
+			object.MeshPtr->Bind();
+			renderer.DrawInstanced(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(),
+				*m_GeometryInstancedShader, instances.Count);
 		}
 	}
 
```

The forward path has helper functions that took a `SceneObject`. They take the parts now.

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.h`:**

```diff
 // Chapter 47: Helpers are protected, the deferred path draws some objects forward.
 // Chapter 48: Runs SSAO and passes the result to the lighting shaders.
 // Chapter 49: The same for SSR.
+// Chapter 52: Draws a Transform and a MeshRenderer instead of a SceneObject.
 
 #pragma once
 
...
 
 namespace VizEngine
 {
-	struct SceneObject;
+	struct Transform;
+	struct MeshRenderer;
+
 	/**
 	 * Traditional forward rendering path.
 	 * Each object is fully shaded in a single pass with all lights.
...
 		/**
 		 * Render a single object with PBR material.
 		 */
-		void RenderSingleObject(SceneObject& obj, const RenderPassData& data);
+		void RenderSingleObject(const Transform& transform, const MeshRenderer& object, const RenderPassData& data);
 
 		/**
 		 * Render an instanced object with the instanced shader.
 		 */
-		void RenderInstancedObject(SceneObject& obj, const RenderPassData& data);
+		void RenderInstancedObject(const MeshRenderer& object, int count, const RenderPassData& data);
 	};
 }
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff
 #include "VizEngine/OpenGL/Texture.h"
 #include "VizEngine/OpenGL/Framebuffer.h"
 #include "VizEngine/Core/Scene.h"
-#include "VizEngine/Core/SceneObject.h"
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/Core/Light.h"
 #include "VizEngine/Core/Mesh.h"
...
 	void ForwardRenderPath::RenderOpaqueObjects(const RenderPassData& data)
 	{
 		// Opaque objects first (transparent ones wait for ExecuteTransparent)
-		// Nothing is added or removed during a pass, so pointers to components are safe here
-		std::vector<SceneObject*> opaqueObjects;
-
-		for (auto [entity, obj] : data.ScenePtr->GetRegistry().view<SceneObject>().each())
+		for (auto [entity, transform, object] :
+			data.ScenePtr->GetRegistry().view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
 		{
-			if (!obj.Active || !obj.MeshPtr) continue;
-
-			if (obj.InstanceCount <= 0 && !obj.IsTransparent())
-				opaqueObjects.push_back(&obj);
-		}
-
-		// Render opaque objects
-		for (SceneObject* obj : opaqueObjects)
-		{
-			RenderSingleObject(*obj, data);
+			if (object.MeshPtr && !object.Surface.IsTransparent())
+				RenderSingleObject(transform, object, data);
 		}
 		data.RendererPtr->DisableFaceCulling();  // RenderSingleObject() may leave it on (Chapter 42c)
 
 		RenderInstancedObjects(data);
...
 
 	void ForwardRenderPath::RenderInstancedObjects(const RenderPassData& data)
 	{
-		for (auto [entity, obj] : data.ScenePtr->GetRegistry().view<SceneObject>().each())
+		for (auto [entity, object, instances] :
+			data.ScenePtr->GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Disabled>).each())
 		{
-			if (obj.Active && obj.MeshPtr && obj.InstanceCount > 0)
-				RenderInstancedObject(obj, data);
+			if (object.MeshPtr)
+				RenderInstancedObject(object, instances.Count, data);
 		}
 	}
 
...
 		shader->SetBool("u_UseSSAO", false);
 		shader->SetBool("u_UseSSR", false);
 
-		std::vector<SceneObject*> transparentObjects;
-		for (auto [entity, obj] : data.ScenePtr->GetRegistry().view<SceneObject>().each())
+		auto& registry = data.ScenePtr->GetRegistry();
+		std::vector<entt::entity> transparentObjects;
+		for (auto [entity, transform, object] :
+			registry.view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
 		{
-			if (!obj.Active || !obj.MeshPtr) continue;
-			if (obj.InstanceCount <= 0 && obj.IsTransparent())
-				transparentObjects.push_back(&obj);
+			if (object.MeshPtr && object.Surface.IsTransparent())
+				transparentObjects.push_back(entity);
 		}
 
 		// The other lighting uniforms are still set from Execute()
...
 		{
 			glm::vec3 camPos = data.CameraPtr->GetPosition();
 			std::sort(transparentObjects.begin(), transparentObjects.end(),
-				[&camPos](const SceneObject* a, const SceneObject* b) {
-					float distA = glm::length(a->ObjectTransform.Position - camPos);
-					float distB = glm::length(b->ObjectTransform.Position - camPos);
+				[&](entt::entity a, entt::entity b) {
+					float distA = glm::length(registry.get<Transform>(a).Position - camPos);
+					float distB = glm::length(registry.get<Transform>(b).Position - camPos);
 					return distA > distB;
 				});
 
...
 			renderer.SetDepthMask(false);
 
-			for (SceneObject* obj : transparentObjects)
+			for (entt::entity entity : transparentObjects)
 			{
-				RenderSingleObject(*obj, data);
+				RenderSingleObject(registry.get<Transform>(entity), registry.get<MeshRenderer>(entity), data);
 			}
 
 			renderer.DisableFaceCulling();
...
 		}
 	}
 
-	void ForwardRenderPath::RenderSingleObject(SceneObject& obj, const RenderPassData& data)
+	void ForwardRenderPath::RenderSingleObject(const Transform& transform, const MeshRenderer& object,
+		const RenderPassData& data)
 	{
+		const Material& surface = object.Surface;
 		auto& material = *data.Material;
 		auto shader = material.GetShader();
 		auto& renderer = *data.RendererPtr;
 
 		// Set PBR properties via material (uploaded during material.Bind())
-		material.SetAlbedo(glm::vec3(obj.Color));
-		material.SetAlpha(obj.Color.a);
-		material.SetAlphaCutoff(obj.GetCutoff());
-		material.SetMetallic(obj.Metallic);
-		material.SetRoughness(obj.Roughness);
-		material.SetAO(obj.AO);
-
-		if (obj.TexturePtr)
-			material.SetAlbedoTexture(obj.TexturePtr);
-		else
-			material.SetAlbedoTexture(nullptr);
+		material.SetAlbedo(glm::vec3(surface.BaseColor));
+		material.SetAlpha(surface.BaseColor.a);
+		material.SetAlphaCutoff(surface.GetCutoff());
+		material.SetMetallic(surface.Metallic);
+		material.SetRoughness(surface.Roughness);
+		material.SetAO(surface.AO);
 
 		// Shared material: every map is set or cleared per object, or the previous object's map would leak onto this one
-		material.SetNormalTexture(obj.NormalTexturePtr);
-		material.SetMetallicRoughnessTexture(obj.MetallicRoughnessTexturePtr);
-		material.SetAOTexture(obj.OcclusionTexturePtr);
-		material.SetEmissiveTexture(obj.EmissiveTexturePtr);
-		material.SetEmissiveFactor(obj.EmissiveFactor);
+		material.SetAlbedoTexture(surface.BaseColorTexture);
+		material.SetNormalTexture(surface.NormalTexture);
+		material.SetMetallicRoughnessTexture(surface.MetallicRoughnessTexture);
+		material.SetAOTexture(surface.OcclusionTexture);
+		material.SetEmissiveTexture(surface.EmissiveTexture);
+		material.SetEmissiveFactor(surface.EmissiveFactor);
 
 		// Bind material: shader + textures + PBR uniform upload
 		material.Bind();
 
 		// Set per-object matrices directly on shader (after Bind ensures shader is active)
-		glm::mat4 model = obj.ObjectTransform.GetModelMatrix();
+		glm::mat4 model = transform.GetModelMatrix();
 		glm::mat3 normalMatrix = glm::transpose(glm::inverse(glm::mat3(model)));
 		shader->SetMatrix4fv("u_Model", model);
 		shader->SetMatrix3fv("u_NormalMatrix", normalMatrix);
 
 		// Without the back faces, glass has one layer per object (Chapter 33)
-		obj.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
+		surface.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
 
-		obj.MeshPtr->Bind();
-		renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), *shader);
+		object.MeshPtr->Bind();
+		renderer.Draw(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(), *shader);
 	}
 
-	void ForwardRenderPath::RenderInstancedObject(SceneObject& obj, const RenderPassData& data)
+	void ForwardRenderPath::RenderInstancedObject(const MeshRenderer& object, int count, const RenderPassData& data)
 	{
 		if (!data.InstancedShader) return;
 
...
 			shader.SetVec3("u_DirLightColor", glm::vec3(0.0f));
 		}
 
-		shader.SetVec3("u_ObjectColor", glm::vec3(obj.Color));
+		shader.SetVec3("u_ObjectColor", glm::vec3(object.Surface.BaseColor));
 		UploadAmbientOcclusion(shader);
 
-		obj.MeshPtr->Bind();
+		object.MeshPtr->Bind();
 		renderer.DrawInstanced(
-			obj.MeshPtr->GetVertexArray(),
-			obj.MeshPtr->GetIndexBuffer(),
+			object.MeshPtr->GetVertexArray(),
+			object.MeshPtr->GetIndexBuffer(),
 			shader,
-			obj.InstanceCount
+			count
 		);
 
 		// Re-bind the PBR material shader so subsequent objects use the correct program
```

Three things are different from the other passes:

**The opaque objects need no list any more.** The code collected pointers and then drew them in a second loop. It drew them in the same order, so one loop is enough.

**The transparent objects still need one,** because we sort them by distance. We store entities now. Two pointers for each object, one for each component, would work too, but an entity is smaller and you can ask it for anything.

**`material` and `surface`** are two things in `RenderSingleObject()`. `surface` is what the object has. `material` is the one `PBRMaterial` that all objects share, and it brings the values to the shader (**Chapter 42**).

The outline is the last place in the engine:

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "VizEngine/OpenGL/FullscreenQuad.h"
 #include "VizEngine/OpenGL/GPUTimer.h"
 #include "VizEngine/Core/Scene.h"
-#include "VizEngine/Core/SceneObject.h"
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/Core/Light.h"
 #include "VizEngine/Core/Mesh.h"
...
 
 		// The object may be gone since it was selected (Chapter 51)
 		auto& registry = scene.GetRegistry();
-		if (!registry.valid(m_SelectedObject) || !registry.all_of<SceneObject>(m_SelectedObject)) return;
-
-		auto& obj = registry.get<SceneObject>(m_SelectedObject);
-		if (!obj.Active || !obj.MeshPtr) return;
+		if (!registry.valid(m_SelectedObject)) return;
 
+		// Lights and cameras have no mesh to outline (Chapter 52).
 		// Instanced objects get no outline: both passes place the mesh with u_Model, but an instanced
 		// object's transforms live in its instance buffer, so we would outline a mesh that is not there
-		if (obj.InstanceCount > 0) return;
+		if (!registry.all_of<Transform, MeshRenderer>(m_SelectedObject)) return;
+		if (registry.any_of<Instances, Disabled>(m_SelectedObject)) return;
+
+		const glm::mat4 model = registry.get<Transform>(m_SelectedObject).GetModelMatrix();
+		const auto& mesh = registry.get<MeshRenderer>(m_SelectedObject).MeshPtr;
+		const Material& surface = registry.get<MeshRenderer>(m_SelectedObject).Surface;
+		if (!mesh) return;
 
 		// The same faces and fragments as in the main pass (Chapter 42c)
-		obj.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
+		surface.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
 
 		// Pass 1: Fill stencil buffer only. The object is already on screen, so color and depth stay untouched
 		renderer.ClearStencil();
...
 			shader->Bind();
 			shader->SetMatrix4fv("u_View", camera.GetViewMatrix());
 			shader->SetMatrix4fv("u_Projection", camera.GetProjectionMatrix());
-			shader->SetMatrix4fv("u_Model", obj.ObjectTransform.GetModelMatrix());
-			obj.BindAlpha(*shader);
+			shader->SetMatrix4fv("u_Model", model);
+			surface.BindAlpha(*shader);
 
-			obj.MeshPtr->Bind();
-			renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), *shader);
+			mesh->Bind();
+			renderer.Draw(mesh->GetVertexArray(), mesh->GetIndexBuffer(), *shader);
 		}
 
 		renderer.SetColorMask(true);
...
 		m_OutlineShader->SetMatrix4fv("u_Projection", camera.GetProjectionMatrix());
 		m_OutlineShader->SetVec4("u_OutlineColor", m_OutlineColor);
-		obj.BindAlpha(*m_OutlineShader);
+		surface.BindAlpha(*m_OutlineShader);
 
-		glm::mat4 scaledModel = glm::scale(
-			obj.ObjectTransform.GetModelMatrix(),
-			glm::vec3(m_OutlineScale)
-		);
+		glm::mat4 scaledModel = glm::scale(model, glm::vec3(m_OutlineScale));
 		m_OutlineShader->SetMatrix4fv("u_Model", scaledModel);
 
-		obj.MeshPtr->Bind();
-		renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), *m_OutlineShader);
+		mesh->Bind();
+		renderer.Draw(mesh->GetVertexArray(), mesh->GetIndexBuffer(), *m_OutlineShader);
 
 		// Restore state
 		renderer.DisableFaceCulling();
 		renderer.DisableBlending();
```

The check for `all_of<Transform, MeshRenderer>` matters more than before. Soon you can select a light, and there is nothing to outline.

Nothing in the engine uses `SceneObject` now. Delete its files:

```bash
rm VizEngine/src/VizEngine/Core/SceneObject.h
rm VizEngine/src/VizEngine/Core/SceneObject.cpp
```

In the Windows Command Prompt, use `del` and backslashes.

**Update `VizEngine/CMakeLists.txt`:**

```diff
-    src/VizEngine/Core/SceneObject.cpp
     src/VizEngine/Core/Material.cpp
...
     src/VizEngine/Core/Transform.h
     src/VizEngine/Core/Camera.h
     src/VizEngine/Core/Scene.h
-    src/VizEngine/Core/SceneObject.h
     src/VizEngine/Core/Components.h
     src/VizEngine/Core/Light.h
     src/VizEngine/Core/Model.h
```

If you forget this change, CMake stops with "Cannot find source file".

You can check the engine alone:

```bash
cmake --build build --target VizEngine
```

---

## Step 4: The Sandbox without SceneObject

The Sandbox changes in many places, but always in the same way: ask for the component that you want to change. We start with the objects of the scene.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 
 		// Add a ground plane
 		const entt::entity groundEntity = m_Scene.Add(m_PlaneMesh, "Ground");
-		auto& ground = registry.get<VizEngine::SceneObject>(groundEntity);
-		ground.ObjectTransform.Position = glm::vec3(0.0f, -1.0f, 0.0f);
-		ApplyMaterial(ground, m_Marble);
-		ground.Roughness = 0.3f;  // Polished, so that it reflects the objects (Chapter 49)
+		registry.get<VizEngine::Transform>(groundEntity).Position = glm::vec3(0.0f, -1.0f, 0.0f);
+		auto& ground = registry.get<VizEngine::MeshRenderer>(groundEntity);
+		ground.Surface = m_Marble;
+		ground.Surface.Roughness = 0.3f;  // Polished, so that it reflects the objects (Chapter 49)
 
 		m_SelectedObject = groundEntity;
 
 		// Add a pyramid
 		const entt::entity pyramidEntity = m_Scene.Add(m_PyramidMesh, "Pyramid");
-		auto& pyramid = registry.get<VizEngine::SceneObject>(pyramidEntity);
+		auto& pyramid = registry.get<VizEngine::Transform>(pyramidEntity);
 		registry.emplace<Spin>(pyramidEntity);
-		pyramid.ObjectTransform.Position = glm::vec3(-3.0f, -1.0f, 0.0f);
-		pyramid.ObjectTransform.Scale = glm::vec3(2.0f, 4.0f, 2.0f);
-		ApplyMaterial(pyramid, m_Damask);
+		pyramid.Position = glm::vec3(-3.0f, -1.0f, 0.0f);
+		pyramid.Scale = glm::vec3(2.0f, 4.0f, 2.0f);
+		registry.get<VizEngine::MeshRenderer>(pyramidEntity).Surface = m_Damask;
 
 		// Add a cube
 		const entt::entity cubeEntity = m_Scene.Add(m_CubeMesh, "Cube");
-		auto& cube = registry.get<VizEngine::SceneObject>(cubeEntity);
+		auto& cube = registry.get<VizEngine::Transform>(cubeEntity);
 		registry.emplace<Spin>(cubeEntity);
-		cube.ObjectTransform.Position = glm::vec3(3.0f, 0.0f, 0.0f);
-		cube.ObjectTransform.Scale = glm::vec3(2.0f);
-		ApplyMaterial(cube, m_Wicker);
+		cube.Position = glm::vec3(3.0f, 0.0f, 0.0f);
+		cube.Scale = glm::vec3(2.0f);
+		registry.get<VizEngine::MeshRenderer>(cubeEntity).Surface = m_Wicker;
 
 		// =========================================================================
 		// Load glTF Model
...
 			for (size_t i = 0; i < duckModel->GetMeshCount(); i++)
 			{
 				const entt::entity duckEntity = m_Scene.Add(duckModel->GetMeshes()[i], "Duck");
-				auto& duckObj = registry.get<VizEngine::SceneObject>(duckEntity);
+				auto& duckTransform = registry.get<VizEngine::Transform>(duckEntity);
 				registry.emplace<Spin>(duckEntity);
-				duckObj.ObjectTransform.Position = glm::vec3(0.0f, -1.2f, 3.0f);  // Its lowest point is 0.2 above its origin
-				duckObj.ObjectTransform.Scale = glm::vec3(0.02f);
+				duckTransform.Position = glm::vec3(0.0f, -1.2f, 3.0f);  // Its lowest point is 0.2 above its origin
+				duckTransform.Scale = glm::vec3(0.02f);
 
 				// Copy material properties from glTF
-				ApplyMaterial(duckObj, duckModel->GetMaterialForMesh(i));
+				registry.get<VizEngine::MeshRenderer>(duckEntity).Surface = duckModel->GetMaterialForMesh(i);
 			}
 		}
 		else
...
 		if (bottleModel && bottleModel->GetMeshCount() > 0)
 		{
 			const entt::entity bottleEntity = m_Scene.Add(bottleModel->GetMeshes()[0], "Water Bottle");
-			auto& bottle = registry.get<VizEngine::SceneObject>(bottleEntity);
+			auto& bottle = registry.get<VizEngine::Transform>(bottleEntity);
 			registry.emplace<Spin>(bottleEntity);
-			bottle.ObjectTransform.Position = glm::vec3(1.5f, 0.042f, -5.0f);
-			bottle.ObjectTransform.Scale = glm::vec3(8.0f);
-			bottle.ObjectTransform.Rotation.y = glm::radians(-80.0f);  // Logo and display towards the camera
-			ApplyMaterial(bottle, bottleModel->GetMaterialForMesh(0));
+			bottle.Position = glm::vec3(1.5f, 0.042f, -5.0f);
+			bottle.Scale = glm::vec3(8.0f);
+			bottle.Rotation.y = glm::radians(-80.0f);  // Logo and display towards the camera
+			registry.get<VizEngine::MeshRenderer>(bottleEntity).Surface = bottleModel->GetMaterialForMesh(0);
 		}
 		else
 		{
...
 
 		// Add a sphere
 		const entt::entity sphereEntity = m_Scene.Add(m_SphereMesh, "Sphere");
-		auto& sphere = registry.get<VizEngine::SceneObject>(sphereEntity);
+		auto& sphere = registry.get<VizEngine::Transform>(sphereEntity);
 		registry.emplace<Spin>(sphereEntity);
-		sphere.ObjectTransform.Position = glm::vec3(-1.5f, 0.0f, -4.0f);
-		ApplyMaterial(sphere, m_Gold);
+		sphere.Position = glm::vec3(-1.5f, 0.0f, -4.0f);
+		registry.get<VizEngine::MeshRenderer>(sphereEntity).Surface = m_Gold;
 
 		// Add a transparent glass pane
 		const entt::entity glassEntity = m_Scene.Add(m_CubeMesh, "Glass Pane");
-		auto& glass = registry.get<VizEngine::SceneObject>(glassEntity);
-		glass.ObjectTransform.Position = glm::vec3(0.0f, 3.0f, -2.0f);
-		glass.ObjectTransform.Scale = glm::vec3(4.0f, 4.0f, 0.1f);
-		glass.Color = glm::vec4(0.3f, 0.6f, 0.9f, 0.4f);  // Blue tint, 40% opacity
+		auto& glassTransform = registry.get<VizEngine::Transform>(glassEntity);
+		glassTransform.Position = glm::vec3(0.0f, 3.0f, -2.0f);
+		glassTransform.Scale = glm::vec3(4.0f, 4.0f, 0.1f);
+
+		auto& glass = registry.get<VizEngine::MeshRenderer>(glassEntity);
+		glass.Surface.BaseColor = glm::vec4(0.3f, 0.6f, 0.9f, 0.4f);  // Blue tint, 40% opacity
 
 		// =========================================================================
 		// Lighting
```

`ApplyMaterial()` copied nine fields from a `Material` to a `SceneObject`. Now both sides have the same type, and one assignment does it.

The systems ask for a `Transform` instead of a `SceneObject`. This small change is what the whole chapter is about, although you cannot see its effect yet:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			else
 			{
 				// Put the object back to the height it has without Hover
-				registry.get<VizEngine::SceneObject>(entity).ObjectTransform.Position.y -= registry.get<Hover>(entity).Offset;
+				registry.get<VizEngine::Transform>(entity).Position.y -= registry.get<Hover>(entity).Offset;
 				registry.remove<Hover>(entity);
 			}
 		}
...
 	// Each one visits the entities that have all the components in its view, in no special order
 	void UpdateSpin(float deltaTime)
 	{
-		for (auto [entity, obj, spin] : m_Scene.GetRegistry().view<VizEngine::SceneObject, Spin>().each())
-			obj.ObjectTransform.Rotation.y += spin.Speed * deltaTime;
+		for (auto [entity, transform, spin] : m_Scene.GetRegistry().view<VizEngine::Transform, Spin>().each())
+			transform.Rotation.y += spin.Speed * deltaTime;
 	}
 
 	void UpdateHover(float deltaTime)
 	{
-		for (auto [entity, obj, hover] : m_Scene.GetRegistry().view<VizEngine::SceneObject, Hover>().each())
+		for (auto [entity, transform, hover] : m_Scene.GetRegistry().view<VizEngine::Transform, Hover>().each())
 		{
 			hover.Time += hover.Speed * deltaTime;
 
...
 			const float offset = hover.Height * (0.5f - 0.5f * std::cos(hover.Time));
 
 			// Add only the change, so that the panel can still move the object
-			obj.ObjectTransform.Position.y += offset - hover.Offset;
+			transform.Position.y += offset - hover.Offset;
 			hover.Offset = offset;
 		}
 	}
```

The buttons for new objects, and the function that nobody needs any more:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		if (uiManager.Button("Add Pyramid"))
 		{
 			const entt::entity newEntity = m_Scene.Add(m_PyramidMesh, "Pyramid " + std::to_string(m_NextObjectID++));
-			auto& newObj = registry.get<VizEngine::SceneObject>(newEntity);
 			registry.emplace<Spin>(newEntity);
-			newObj.ObjectTransform.Scale = glm::vec3(2.0f, 4.0f, 2.0f);
-			ApplyMaterial(newObj, m_Damask);
+			registry.get<VizEngine::Transform>(newEntity).Scale = glm::vec3(2.0f, 4.0f, 2.0f);
+			registry.get<VizEngine::MeshRenderer>(newEntity).Surface = m_Damask;
 		}
 		uiManager.SameLine();
 		if (uiManager.Button("Add Cube"))
 		{
 			const entt::entity newEntity = m_Scene.Add(m_CubeMesh, "Cube " + std::to_string(m_NextObjectID++));
-			auto& newObj = registry.get<VizEngine::SceneObject>(newEntity);
 			registry.emplace<Spin>(newEntity);
-			newObj.ObjectTransform.Scale = glm::vec3(2.0f);
-			ApplyMaterial(newObj, m_Wicker);
+			registry.get<VizEngine::Transform>(newEntity).Scale = glm::vec3(2.0f);
+			registry.get<VizEngine::MeshRenderer>(newEntity).Surface = m_Wicker;
 		}
 		if (m_DuckMesh)
 		{
...
 			if (uiManager.Button("Add Duck"))
 			{
 				const entt::entity newEntity = m_Scene.Add(m_DuckMesh, "Duck " + std::to_string(m_NextObjectID++));
-				auto& newObj = registry.get<VizEngine::SceneObject>(newEntity);
 				registry.emplace<Spin>(newEntity);
-				newObj.ObjectTransform.Scale = glm::vec3(0.02f);
-				ApplyMaterial(newObj, m_DuckMaterial);
+				registry.get<VizEngine::Transform>(newEntity).Scale = glm::vec3(0.02f);
+				registry.get<VizEngine::MeshRenderer>(newEntity).Surface = m_DuckMaterial;
 			}
 		}
 		uiManager.SameLine();
 		if (uiManager.Button("Add Sphere"))
 		{
 			const entt::entity newEntity = m_Scene.Add(m_SphereMesh, "Sphere " + std::to_string(m_NextObjectID++));
-			auto& newObj = registry.get<VizEngine::SceneObject>(newEntity);
 			registry.emplace<Spin>(newEntity);
-			newObj.Color = glm::vec4(0.8f, 0.2f, 0.2f, 1.0f);
-			newObj.Metallic = 0.5f;
-			newObj.Roughness = 0.3f;
+			auto& surface = registry.get<VizEngine::MeshRenderer>(newEntity).Surface;
+			surface.BaseColor = glm::vec4(0.8f, 0.2f, 0.2f, 1.0f);
+			surface.Metallic = 0.5f;
+			surface.Roughness = 0.3f;
 		}
 		uiManager.Separator();
 
...
 		return material;
 	}
 
-	// Copy everything a glTF material holds to an object
-	static void ApplyMaterial(VizEngine::SceneObject& obj, const VizEngine::Material& material)
-	{
-		obj.Color = material.BaseColor;
-		obj.Roughness = material.Roughness;
-		obj.Metallic = material.Metallic;
-		obj.AO = material.AO;
-		obj.TexturePtr = material.BaseColorTexture;
-		obj.NormalTexturePtr = material.NormalTexture;
-		obj.MetallicRoughnessTexturePtr = material.MetallicRoughnessTexture;
-		obj.OcclusionTexturePtr = material.OcclusionTexture;
-		obj.EmissiveTexturePtr = material.EmissiveTexture;
-		obj.EmissiveFactor = material.EmissiveFactor;
-		obj.Alpha = material.Alpha;
-		obj.AlphaCutoff = material.AlphaCutoff;
-		obj.DoubleSided = material.DoubleSided;
-	}
-
 	// A small color grading LUT: dark colors turn toward teal, bright colors toward orange
 	static std::unique_ptr<VizEngine::Texture3D> CreateTealOrangeLUT()
 	{
...
 		const entt::entity flowersEntity = m_Scene.Add(model->GetMeshes()[0], "Flowers");
-		auto& flowers = registry.get<VizEngine::SceneObject>(flowersEntity);
-		flowers.ObjectTransform.Position = position + scale * glm::vec3(0.0016f, 0.0380f, -0.0022f);
-		flowers.ObjectTransform.Scale = glm::vec3(scale);
-		ApplyMaterial(flowers, model->GetMaterialForMesh(0));
+		auto& flowers = registry.get<VizEngine::Transform>(flowersEntity);
+		flowers.Position = position + scale * glm::vec3(0.0016f, 0.0380f, -0.0022f);
+		flowers.Scale = glm::vec3(scale);
+		registry.get<VizEngine::MeshRenderer>(flowersEntity).Surface = model->GetMaterialForMesh(0);
 
 		const entt::entity vaseEntity = m_Scene.Add(model->GetMeshes()[1], "Vase");
-		auto& vase = registry.get<VizEngine::SceneObject>(vaseEntity);
-		vase.ObjectTransform.Position = position;
-		vase.ObjectTransform.Rotation.x = glm::radians(90.0f);
-		vase.ObjectTransform.Scale = glm::vec3(scale);
-		ApplyMaterial(vase, model->GetMaterialForMesh(1));
+		auto& vase = registry.get<VizEngine::Transform>(vaseEntity);
+		vase.Position = position;
+		vase.Rotation.x = glm::radians(90.0f);
+		vase.Scale = glm::vec3(scale);
+		registry.get<VizEngine::MeshRenderer>(vaseEntity).Surface = model->GetMaterialForMesh(1);
 	}
 
```

### The panel

The list shows all entities that have a `Name`. The part for the selected object moves to a function of its own.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	{
 		auto& registry = m_Scene.GetRegistry();
 
-		uiManager.Text("Objects (%zu)", m_Scene.Size());
+		auto objects = registry.view<VizEngine::Name>();
+		uiManager.Text("Entities (%zu)", objects.size());
 		uiManager.Separator();
 
 		// A view starts with the newest entity, so go backwards to see the oldest first
-		auto objects = registry.view<VizEngine::SceneObject>();
 		for (auto it = objects.rbegin(); it != objects.rend(); ++it)
 		{
 			const entt::entity entity = *it;
-			if (uiManager.Selectable(objects.get<VizEngine::SceneObject>(entity).Name.c_str(), entity == m_SelectedObject))
+			if (uiManager.Selectable(objects.get<VizEngine::Name>(entity).Value.c_str(), entity == m_SelectedObject))
 			{
 				m_SelectedObject = entity;
 			}
...
 		// Edit selected object
 		if (registry.valid(m_SelectedObject))
 		{
-			auto& obj = registry.get<VizEngine::SceneObject>(m_SelectedObject);
-
-			uiManager.Text("Selected: %s", obj.Name.c_str());
-			uiManager.Checkbox("Active", &obj.Active);
-
-			uiManager.Separator();
-			uiManager.Text("Transform");
-			uiManager.DragFloat3("Position", &obj.ObjectTransform.Position.x, 0.1f);
-
-			glm::vec3 rotDegrees = obj.ObjectTransform.GetRotationDegrees();
-			if (uiManager.DragFloat3("Rotation", &rotDegrees.x, 1.0f))
-			{
-				obj.ObjectTransform.SetRotationDegrees(rotDegrees);
-			}
-
-			uiManager.DragFloat3("Scale", &obj.ObjectTransform.Scale.x, 0.01f, 0.001f, 10.0f);
-
-			uiManager.Separator();
-			uiManager.Text("Material");
-			DrawPresets(uiManager, obj);
-			uiManager.ColorEdit4("Color", &obj.Color.x);
-			uiManager.SliderFloat("Roughness", &obj.Roughness, 0.05f, 1.0f);
-			uiManager.SliderFloat("Metallic", &obj.Metallic, 0.0f, 1.0f);
-			uiManager.SliderFloat("AO", &obj.AO, 0.0f, 1.0f);
-			uiManager.DragFloat3("Emissive", &obj.EmissiveFactor.x, 0.05f, 0.0f, 100.0f);
-
-			// How the alpha is used, and the back of the surface (Chapter 42c)
-			using AlphaMode = VizEngine::Material::AlphaMode;
-			const char* const alphaModes[] = { "Opaque", "Mask", "Blend" };
-			int alphaMode = static_cast<int>(obj.Alpha);
-			if (uiManager.Combo("Alpha Mode", &alphaMode, alphaModes, 3))
-				obj.Alpha = static_cast<AlphaMode>(alphaMode);
-			if (obj.Alpha == AlphaMode::Mask)
-				uiManager.SliderFloat("Alpha Cutoff", &obj.AlphaCutoff, 0.0f, 1.0f);
-			uiManager.Checkbox("Double-Sided", &obj.DoubleSided);
-
-			// Instances take their transforms from the instance buffer, so these would do nothing there
-			if (obj.InstanceCount == 0)
-			{
-				uiManager.Separator();
-				DrawComponents(uiManager, m_SelectedObject);
-			}
-
-			uiManager.Separator();
-			if (uiManager.Button("Delete Object"))
-			{
-				m_Scene.Remove(m_SelectedObject);
-				m_SelectedObject = entt::null;
-			}
+			DrawSelectedObject(uiManager, m_SelectedObject);
 		}
 
 		uiManager.Separator();
...
 		uiManager.SliderFloat("Outline Scale", &m_OutlineScale, 1.01f, 1.3f);
 	}
 
+	// One part for each component that the entity has (Chapter 52)
+	void DrawSelectedObject(VizEngine::UIManager& uiManager, entt::entity entity)
+	{
+		auto& registry = m_Scene.GetRegistry();
+
+		uiManager.Text("Selected: %s", registry.get<VizEngine::Name>(entity).Value.c_str());
+
+		bool active = m_Scene.IsEnabled(entity);
+		if (uiManager.Checkbox("Active", &active))
+			m_Scene.SetEnabled(entity, active);
+
+		if (auto* transform = registry.try_get<VizEngine::Transform>(entity))
+		{
+			uiManager.Separator();
+			uiManager.Text("Transform");
+			uiManager.DragFloat3("Position", &transform->Position.x, 0.1f);
+
+			glm::vec3 rotDegrees = transform->GetRotationDegrees();
+			if (uiManager.DragFloat3("Rotation", &rotDegrees.x, 1.0f))
+			{
+				transform->SetRotationDegrees(rotDegrees);
+			}
+
+			uiManager.DragFloat3("Scale", &transform->Scale.x, 0.01f, 0.001f, 10.0f);
+		}
+
+		if (auto* object = registry.try_get<VizEngine::MeshRenderer>(entity))
+		{
+			uiManager.Separator();
+			uiManager.Text("Material");
+			DrawPresets(uiManager, object->Surface);
+			uiManager.ColorEdit4("Color", &object->Surface.BaseColor.x);
+			uiManager.SliderFloat("Roughness", &object->Surface.Roughness, 0.05f, 1.0f);
+			uiManager.SliderFloat("Metallic", &object->Surface.Metallic, 0.0f, 1.0f);
+			uiManager.SliderFloat("AO", &object->Surface.AO, 0.0f, 1.0f);
+			uiManager.DragFloat3("Emissive", &object->Surface.EmissiveFactor.x, 0.05f, 0.0f, 100.0f);
+
+			// How the alpha is used, and the back of the surface (Chapter 42c)
+			using AlphaMode = VizEngine::Material::AlphaMode;
+			const char* const alphaModes[] = { "Opaque", "Mask", "Blend" };
+			int alphaMode = static_cast<int>(object->Surface.Alpha);
+			if (uiManager.Combo("Alpha Mode", &alphaMode, alphaModes, 3))
+				object->Surface.Alpha = static_cast<AlphaMode>(alphaMode);
+			if (object->Surface.Alpha == AlphaMode::Mask)
+				uiManager.SliderFloat("Alpha Cutoff", &object->Surface.AlphaCutoff, 0.0f, 1.0f);
+			uiManager.Checkbox("Double-Sided", &object->Surface.DoubleSided);
+		}
+
+		// Spin and Hover change a Transform. Instances have none
+		if (registry.all_of<VizEngine::Transform>(entity))
+		{
+			uiManager.Separator();
+			DrawComponents(uiManager, entity);
+		}
+
+		uiManager.Separator();
+		if (uiManager.Button("Delete Object"))
+		{
+			m_Scene.Remove(entity);
+			m_SelectedObject = entt::null;
+		}
+	}
+
 	// Add, change and remove the components of the Sandbox (Chapter 51)
 	void DrawComponents(VizEngine::UIManager& uiManager, entt::entity entity)
 	{
...
 	// Copies a preset of the factory into the surface of an object (Chapter 42)
-	void DrawPresets(VizEngine::UIManager& uiManager, VizEngine::SceneObject& obj)
+	void DrawPresets(VizEngine::UIManager& uiManager, VizEngine::Material& surface)
 	{
...
 		// A new material, because the old maps would change the values of the preset
-		ApplyMaterial(obj, VizEngine::Material(glm::vec4(preset->GetAlbedo(), 1.0f), preset->GetMetallic(), preset->GetRoughness()));
+		surface = VizEngine::Material(glm::vec4(preset->GetAlbedo(), 1.0f), preset->GetMetallic(), preset->GetRoughness());
 	}
```

The new function never asks what kind of entity it has. It goes through the components one after the other, and **`try_get()`** gives a pointer if the entity has one. When we add lights, we add a part for `PointLight` and leave the rest alone.

`IsEnabled()` returns a value and not a reference, so the checkbox gets a local `bool`. If you click it, `SetEnabled()` adds or removes the component.

### Instancing

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			m_SceneRenderer->SetOutlineScale(m_OutlineScale);
 			m_SceneRenderer->SetSelectedObject(m_SelectedObject);
 		}
-
-		// =========================================================================
-		// Sync the instancing controls to the scene object
-		// =========================================================================
-		auto& registry = m_Scene.GetRegistry();
-		if (registry.valid(m_InstancedObject))
-		{
-			auto& instancedObj = registry.get<VizEngine::SceneObject>(m_InstancedObject);
-			instancedObj.Active = m_ShowInstancingDemo;
-			instancedObj.Color = glm::vec4(m_InstanceColor, 1.0f);
-		}
 	}
 
 	void OnRender() override
...
 
 	void DrawSceneControls(VizEngine::UIManager& uiManager)
 	{
+		auto& registry = m_Scene.GetRegistry();
+
 		uiManager.Text("Background");
 		uiManager.ColorEdit4("Clear Color", m_ClearColor);
 		uiManager.Separator();
...
 		if (uiManager.Checkbox("Enable Normal Maps", &m_EnableNormalMaps))
 		{
 			// The renderer draws what the scene says, so change the scene
-			for (auto [entity, obj] : m_Scene.GetRegistry().view<VizEngine::SceneObject>().each())
+			for (auto [entity, object] : registry.view<VizEngine::MeshRenderer>().each())
 			{
 				for (const auto* material : { &m_Marble, &m_Damask, &m_Wicker, &m_Gold })
 				{
-					if (obj.TexturePtr == material->BaseColorTexture)
-						obj.NormalTexturePtr = m_EnableNormalMaps ? material->NormalTexture : nullptr;
+					if (object.Surface.BaseColorTexture == material->BaseColorTexture)
+						object.Surface.NormalTexture = m_EnableNormalMaps ? material->NormalTexture : nullptr;
 				}
 			}
 		}
 
 		// No controls after the instanced object was deleted
-		if (m_Scene.GetRegistry().valid(m_InstancedObject))
+		for (auto [entity, object, instances] : registry.view<VizEngine::MeshRenderer, VizEngine::Instances>().each())
 		{
 			uiManager.Separator();
 			uiManager.Text("Instancing");
-			uiManager.Checkbox("Show Instancing Demo", &m_ShowInstancingDemo);
-			uiManager.ColorEdit3("Instance Color", &m_InstanceColor.x);
-			if (m_ShowInstancingDemo)
-				uiManager.Text("%d cubes, drawn in 1 draw call", m_InstanceCount);
+			bool show = m_Scene.IsEnabled(entity);
+			if (uiManager.Checkbox("Show Instancing Demo", &show))
+				m_Scene.SetEnabled(entity, show);
+			uiManager.ColorEdit3("Instance Color", &object.Surface.BaseColor.x);
+			if (show)
+				uiManager.Text("%d cubes, drawn in 1 draw call", instances.Count);
 		}
 	}
 
...
 	void SetupInstancingDemo()
 	{
 		// Create a dedicated cube mesh for instancing (separate VAO from scene cubes)
-		m_InstancedCubeMesh = std::shared_ptr<VizEngine::Mesh>(VizEngine::Mesh::CreateCube().release());
+		auto mesh = std::shared_ptr<VizEngine::Mesh>(VizEngine::Mesh::CreateCube().release());
 
 		// Generate a grid of instance transforms
 		const int gridSize = 10;
-		m_InstanceCount = gridSize * gridSize;
-		std::vector<glm::mat4> instanceMatrices(m_InstanceCount);
+		const int instanceCount = gridSize * gridSize;
+		std::vector<glm::mat4> instanceMatrices(instanceCount);
 
 		float spacing = 3.0f;
 		float offset = (gridSize - 1) * spacing * 0.5f;
...
 		}
 
 		// Create instance VBO with transform data
-		m_InstanceVBO = std::make_unique<VizEngine::VertexBuffer>(
+		auto matrices = std::make_shared<VizEngine::VertexBuffer>(
 			instanceMatrices.data(),
-			static_cast<unsigned int>(m_InstanceCount * sizeof(glm::mat4))
+			static_cast<unsigned int>(instanceCount * sizeof(glm::mat4))
 		);
 
 		// Setup instance attributes on the dedicated cube mesh's VAO
...
 		instanceLayout.Push<float>(4);  // Column 2 (location 8)
 		instanceLayout.Push<float>(4);  // Column 3 (location 9)
 
-		m_InstancedCubeMesh->GetVertexArray().LinkInstanceBuffer(*m_InstanceVBO, instanceLayout, 6);
+		mesh->GetVertexArray().LinkInstanceBuffer(*matrices, instanceLayout, 6);
 
 		// Add instanced mesh to the scene so it renders through the main pipeline
-		m_InstancedObject = m_Scene.Add(m_InstancedCubeMesh, "Instanced Cubes");
-		auto& instancedObj = m_Scene.GetRegistry().get<VizEngine::SceneObject>(m_InstancedObject);
-		instancedObj.InstanceCount = m_InstanceCount;
-		instancedObj.Color = glm::vec4(m_InstanceColor, 1.0f);
-		instancedObj.Active = m_ShowInstancingDemo;
+		// The entity is the only owner of mesh and buffer, so both go when it is deleted (Chapter 52)
+		auto& registry = m_Scene.GetRegistry();
+		const entt::entity entity = m_Scene.Create("Instanced Cubes");
+		registry.emplace<VizEngine::Instances>(entity, instanceCount, matrices);
+		auto& object = registry.emplace<VizEngine::MeshRenderer>(entity, mesh);
+		object.Surface.BaseColor = glm::vec4(0.4f, 0.7f, 0.9f, 1.0f);  // Light blue
+		m_Scene.SetEnabled(entity, false);
 
-		VP_INFO("Instancing demo ready: {} instances ({}x{} grid)", m_InstanceCount, gridSize, gridSize);
+		VP_INFO("Instancing demo ready: {} instances ({}x{} grid)", instanceCount, gridSize, gridSize);
 	}
 
 	// Scene Renderer (Chapter 43)
...
 
 	// Chapter 35: Instancing
 	std::shared_ptr<VizEngine::Shader> m_InstancedShader;
-	std::shared_ptr<VizEngine::Mesh> m_InstancedCubeMesh;
-	std::unique_ptr<VizEngine::VertexBuffer> m_InstanceVBO;
-	int m_InstanceCount = 0;
-	entt::entity m_InstancedObject = entt::null;
-	bool m_ShowInstancingDemo = false;
-	glm::vec3 m_InstanceColor = glm::vec3(0.4f, 0.7f, 0.9f);  // Light blue
 
 	// Duck model assets (for spawning)
 	std::shared_ptr<VizEngine::Mesh> m_DuckMesh;
```

Five members are gone, and the block that copied two of them to the object in every frame. The checkbox and the color picker now change the components directly. The panel does not store the entity either. It asks the registry who has `Instances`, and shows nothing if the answer is nobody.

`SetupInstancingDemo()` still has to link the buffer to the mesh. `Instances` does not do that. It only keeps the buffer alive and tells the renderer how many instances to draw.

Build and run. It is again the same picture, and the list says **Entities (8)**.

---

## Step 5: Lights as Entities

Now we use what we have built. First, `PointLight` gives up its position.

**Update `VizEngine/src/VizEngine/Core/Light.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Light.h
 // Chapter 46: Forward+ Rendering — PointLight has a range, beyond which it adds nothing.
+// Chapter 52: Core Components — both are components. PointLight takes its position from a Transform.
 
 #pragma once
 
...
 
     struct VizEngine_API PointLight
     {
-        glm::vec3 Position = glm::vec3(0.0f, 5.0f, 0.0f);
-
         glm::vec3 Diffuse  = glm::vec3(0.8f, 0.8f, 0.8f);
...
         // 0 = derive it from the brightness and the attenuation factors
         float Range = 0.0f;
 
-        PointLight() = default;
-        PointLight(const glm::vec3& position, const glm::vec3& color)
-            : Position(position), Diffuse(color) {}
-
         // Range for the shader: the explicit one, or the distance where the light drops below 0.01
         float GetRange() const
         {
```

The constructors go too. If we removed only the position from the second one, then `PointLight(somePosition)` would compile, and it would take the position as a color.

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Components.h
-// Chapter 52: Core Components — the parts that SceneObject was made of. Transform is one too, in its own file.
+// Chapter 52: Core Components — the parts that SceneObject was made of.
+// Transform, PointLight and DirectionalLight are components too. They stay in their own files.
 
 #pragma once
 
...
 	};
 
 	// Without data: it only matters whether an entity has it.
-	// The renderer leaves out meshes that are disabled
+	// The renderer leaves out meshes and lights that are disabled
 	struct Disabled {};
 }
```

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
      * Scene owns the entities of the scene and their components (Chapter 51).
      *
      * An entity is only a number. Its components decide what it is: a Transform and a MeshRenderer
-     * make an object that the renderer draws (Chapter 52).
+     * make an object, a Transform and a PointLight make a lamp (Chapter 52).
      * An application can add components of its own.
      */
     class VizEngine_API Scene
```

### Collecting the lights

Until now, the Sandbox told the `SceneRenderer` about each light, and called `ClearPointLights()` and started again when something changed. Now the lights are in the scene, and the scene is passed to the renderer in every frame. So the `LightManager` can fetch them itself.

**Update `VizEngine/src/VizEngine/Renderer/LightManager.h`:**

```diff
 // Chapter 44: Light Management & SSBOs — owns scene lights and streams point lights
 // to the GPU via a Shader Storage Buffer Object.
 // Chapter 46: Position.w carries the range of the light.
+// Chapter 52: Collects the lights of a scene.
 
 #pragma once
 
...
 
 namespace VizEngine
 {
+    class Scene;
+
     /**
      * GPU-side point light struct matching GLSL std430 layout.
      *
...
     static_assert(sizeof(GPUPointLight) == 48, "GPUPointLight must be 48 bytes for std430 compatibility");
 
     /**
-     * LightManager owns the scene's lights and handles GPU upload.
+     * LightManager gathers the lights of a frame and handles GPU upload.
      *
      * Responsibilities:
      *   - Stores DirectionalLight (value, not pointer — no dangling risk)
      *   - Stores an arbitrary number of PointLights (vector, no fixed cap)
      *   - Converts PointLight → GPUPointLight and uploads to SSBO on demand
+     *   - Collects the lights of a scene (Chapter 52)
      *   - Dirty flag: skips re-upload when lights haven't changed
      *
-     * SceneRenderer owns one LightManager and calls Upload() + Bind() each frame
+     * SceneRenderer owns one LightManager and calls Collect(), Upload() and Bind() each frame
      * before dispatching to the active render path.
      */
     class VizEngine_API LightManager
...
         // Mutation (each sets m_Dirty = true)
         // =====================================================================
 
-        void AddPointLight(const PointLight& light);
+        /**
+         * Replace all lights by those of the scene that are not disabled (Chapter 52).
+         * There is one shadow map, so only the first directional light counts.
+         *
+         * SceneRenderer calls this every frame. The functions below are for code that uses
+         * a LightManager without a SceneRenderer.
+         */
+        void Collect(const Scene& scene);
+
+        void AddPointLight(const glm::vec3& position, const PointLight& light);
         void ClearPointLights();
         void SetDirectionalLight(const DirectionalLight& light);
         void ClearDirectionalLight();
...
         // =====================================================================
 
         /**
-         * Convert PointLights to GPUPointLight array and upload to SSBO.
+         * Upload the point lights to the SSBO.
          * No-op if nothing changed since last Upload().
          */
         void Upload();
...
         DirectionalLight         m_DirLight;
         bool                     m_HasDirLight = false;
 
-        std::vector<PointLight>  m_PointLights;
+        std::vector<GPUPointLight> m_PointLights;
 
         std::unique_ptr<ShaderStorageBuffer> m_SSBO;
         bool m_Dirty = true;
```

**Update `VizEngine/src/VizEngine/Renderer/LightManager.cpp`:**

```diff
 // Chapter 44: Light Management & SSBOs
 
 #include "LightManager.h"
+#include "VizEngine/Core/Scene.h"
 
 namespace VizEngine
 {
...
     {
     }
 
-    void LightManager::AddPointLight(const PointLight& light)
+    void LightManager::Collect(const Scene& scene)
     {
-        m_PointLights.push_back(light);
+        const auto& registry = scene.GetRegistry();
+
+        ClearDirectionalLight();
+        for (auto [entity, light] : registry.view<const DirectionalLight>(entt::exclude<Disabled>).each())
+        {
+            SetDirectionalLight(light);
+            break;
+        }
+
+        ClearPointLights();
+        for (auto [entity, transform, light] :
+            registry.view<const Transform, const PointLight>(entt::exclude<Disabled>).each())
+        {
+            AddPointLight(transform.Position, light);
+        }
+    }
+
+    void LightManager::AddPointLight(const glm::vec3& position, const PointLight& light)
+    {
+        // Convert PointLight → GPUPointLight (std430).
+        GPUPointLight gpu;
+        gpu.Position  = glm::vec4(position, light.GetRange());
+        gpu.Color     = glm::vec4(light.Diffuse, 0.0f);  // PBR uses diffuse as radiance
+        gpu.Constant  = light.Constant;
+        gpu.Linear    = light.Linear;
+        gpu.Quadratic = light.Quadratic;
+        m_PointLights.push_back(gpu);
         m_Dirty = true;
     }
 
...
         }
         else
         {
-            // Convert PointLight → GPUPointLight (std430).
-            std::vector<GPUPointLight> gpu;
-            gpu.reserve(m_PointLights.size());
-
-            for (const auto& pl : m_PointLights)
-            {
-                GPUPointLight g;
-                g.Position  = glm::vec4(pl.Position,  pl.GetRange());
-                g.Color     = glm::vec4(pl.Diffuse,   0.0f);  // PBR uses diffuse as radiance
-                g.Constant  = pl.Constant;
-                g.Linear    = pl.Linear;
-                g.Quadratic = pl.Quadratic;
-                g._pad      = 0.0f;
-                gpu.push_back(g);
-            }
-
-            m_SSBO->SetData(gpu.data(), gpu.size() * sizeof(GPUPointLight));
+            m_SSBO->SetData(m_PointLights.data(), m_PointLights.size() * sizeof(GPUPointLight));
         }
 
         m_Dirty = false;
```

**`AddPointLight()`** gets the position as a separate argument. This is the only place where position and light come together, so it can write them into the layout of the GPU at once. `Upload()` has nothing left to convert.

**Only the first sun counts.** We have one shadow map, and it belongs to one direction. If there are several suns, the view starts with the newest.

**We collect in every frame**, even if no light has changed. How much does it cost? On a Ryzen 9 7950X3D, in a build without optimization, `Collect()` and `Upload()` together take 0.007 ms with 5 lights and 0.39 ms with 1029. The dirty flag from **Chapter 44** does not help here, because `Collect()` sets it each time. To save this work, we would have to notice every change to every light, and one moving light would be enough to make it useless.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 49: Owns the SSR effect too, and stores the lit scene for its next frame.
 // Chapter 50: Can draw two render paths next to each other, and measures the passes of both.
 // Chapter 51: The selected object is an entity instead of an index.
+// Chapter 52: The lights come from the scene.
 
 #pragma once
 
...
 	class FullscreenQuad;
 	class PBRMaterial;
 	class Skybox;
-	struct DirectionalLight;
-	struct PointLight;
 
 	/**
 	 * SceneRenderer orchestrates the full rendering pipeline:
...
 		bool GetUseIBL() const { return m_UseIBL; }
 		float GetIBLIntensity() const { return m_IBLIntensity; }
 
-		// Lights (Chapter 44: owned by LightManager, no raw pointers)
-		void SetDirectionalLight(const DirectionalLight& light);
-		void AddPointLight(const PointLight& light);
-		void ClearPointLights();
+		// Lights of the last frame. To change a light, change its components in the scene (Chapter 52)
 		LightManager* GetLightManager() { return m_LightManager.get(); }
 
 		// Lower hemisphere
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 			return;
 
 		// =====================================================================
-		// 0. Light upload (Chapter 44) — convert + stream to SSBO before any pass
+		// 0. Collect the lights of the scene (Chapter 52), upload them before any pass (Chapter 44)
 		// =====================================================================
+		m_LightManager->Collect(scene);
 		m_LightManager->Upload();
 		m_LightManager->Bind(0);
 
...
 		m_BRDFLut = brdfLut;
 	}
 
-	void SceneRenderer::SetDirectionalLight(const DirectionalLight& light)
-	{
-		m_LightManager->SetDirectionalLight(light);
-	}
-
-	void SceneRenderer::AddPointLight(const PointLight& light)
-	{
-		m_LightManager->AddPointLight(light);
-	}
-
-	void SceneRenderer::ClearPointLights()
-	{
-		m_LightManager->ClearPointLights();
-	}
-
 	void SceneRenderer::SetClearColor(const float color[4])
 	{
 		std::copy(color, color + 4, m_ClearColor);
```

`Collect()` has to run before the shadow pass, because that one needs the sun. The three functions for lights are gone. A light that you add with `AddPointLight()` would disappear in the next frame. It is better if such a call does not compile.

### Lights in the Sandbox

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine/OpenGL/GPUTimer.h>
 #include <VizEngine/Renderer/SceneRenderer.h>
 #include <VizEngine/Renderer/PostProcessPipeline.h>
+#include <VizEngine/Renderer/LightManager.h>
 #include <VizEngine/Renderer/ShadowPass.h>
 #include <VizEngine/Renderer/DepthNormalPrepass.h>
 #include <VizEngine/Renderer/SSAOEffect.h>
...
 	float Offset = 0.0f;  // What Hover has added to the height of the object so far
 };
 
+// Groups for the panel Lighting (Chapter 52). They have no data
+struct MainLight {};
+struct SmallLight {};
+
 class Sandbox : public VizEngine::Application
 {
 public:
...
 		// =========================================================================
 		// Lighting
 		// =========================================================================
-		m_Light.Direction = glm::vec3(-0.5f, -1.0f, 0.3f);
-		m_Light.Diffuse = m_SunColor * m_SunIntensity;
+		// The sun is far away: it has a direction, but no Transform
+		auto& sun = registry.emplace<VizEngine::DirectionalLight>(m_Scene.Create("Sun"));
+		sun.Direction = glm::vec3(-0.5f, -1.0f, 0.3f);
+		sun.Diffuse = m_SunColor * m_SunIntensity;
+
+		const glm::vec3 lightPositions[] = {
+			glm::vec3(-10.0f,  10.0f, 10.0f),
+			glm::vec3( 10.0f,  10.0f, 10.0f),
+			glm::vec3(-10.0f, -10.0f, 10.0f),
+			glm::vec3( 10.0f, -10.0f, 10.0f)
+		};
+		for (const glm::vec3& position : lightPositions)
+		{
+			const entt::entity lightEntity = m_Scene.Create("Light " + std::to_string(registry.view<MainLight>().size() + 1));
+			registry.emplace<MainLight>(lightEntity);
+			registry.emplace<VizEngine::Transform>(lightEntity, position);
+			registry.emplace<VizEngine::PointLight>(lightEntity).Diffuse = m_PBRLightColor * m_PBRLightIntensity;
+		}
 
 		// =========================================================================
 		// Camera
...
 		m_SceneRenderer->SetIBLMaps(m_IrradianceMap, m_PrefilteredMap, m_BRDFLut);
 		m_SceneRenderer->SetUseIBL(m_UseIBL);
 		m_SceneRenderer->SetIBLIntensity(m_IBLIntensity);
-		m_SceneRenderer->SetDirectionalLight(m_Light);
-		for (int i = 0; i < 4; ++i)
-		{
-			VizEngine::PointLight pl;
-			pl.Position = m_PBRLightPositions[i];
-			pl.Diffuse  = m_PBRLightColors[i];
-			m_SceneRenderer->AddPointLight(pl);
-		}
 		m_SceneRenderer->SetSkybox(m_Skybox.get());
 		m_SceneRenderer->SetShowSkybox(m_ShowSkybox);
 		m_SceneRenderer->SetClearColor(m_ClearColor);
```

**`MainLight`** and **`SmallLight`** are components without data, like `Disabled`. They group the lights, so that a slider can change one group. The engine does not know them.

The slider for small lights needs a function that adjusts their number:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		return std::make_unique<VizEngine::Texture3D>(size, size, size, data.data());
 	}
 
+	// Chapter 46: many small lights spread over the ground in a spiral
+	void UpdateSmallLights()
+	{
+		auto& registry = m_Scene.GetRegistry();
+
+		// Create or destroy only the difference: each reuse of an entity takes one of its 4095 versions
+		auto smallLights = registry.view<SmallLight>();
+		const auto wanted = static_cast<size_t>(m_SmallLightCount);
+		while (smallLights.size() > wanted)
+			registry.destroy(smallLights.front());
+		while (smallLights.size() < wanted)
+		{
+			// Without a Name, so that they do not fill the object list
+			const entt::entity entity = registry.create();
+			registry.emplace<SmallLight>(entity);
+			registry.emplace<VizEngine::Transform>(entity);
+			registry.emplace<VizEngine::PointLight>(entity);
+		}
+
+		int i = 0;
+		for (auto [entity, transform, light] : registry.view<VizEngine::Transform, VizEngine::PointLight, SmallLight>().each())
+		{
+			const float t = (i + 0.5f) / static_cast<float>(m_SmallLightCount);
+			const float angle = i * 2.39996f;  // Golden angle: even spacing
+			const float radius = 12.0f * std::sqrt(t);
+
+			transform.Position = glm::vec3(radius * std::cos(angle), -0.5f, radius * std::sin(angle));
+			light.Diffuse = 2.0f * (0.5f + 0.5f * glm::cos(glm::vec3(0.0f, 2.1f, 4.2f) + i * 1.7f));
+			light.Range = m_SmallLightRange;
+			++i;
+		}
+	}
+
 	// Chapter 42c: one model with both kinds of alpha. The leaves are cut out, the glass is blended
 	void CreateVase()
 	{
```

The simple way would be to destroy all small lights and create new ones. Remember the version of an entity: it has 12 bits. While you drag the slider, that would use up one version per frame, and after about a minute an old handle would seem valid again. So we create or destroy only the difference.

`front()` is the newest entity of the view. A view that has only one component knows its exact size, so `size()` is correct after each step.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 
 	void DrawLighting(VizEngine::UIManager& uiManager)
 	{
-		uiManager.Text("Directional Light");
-		if (uiManager.DragFloat3("Direction", &m_Light.Direction.x, 0.01f, -1.0f, 1.0f))
-			m_SceneRenderer->SetDirectionalLight(m_Light);
-		bool sunChanged = uiManager.SliderFloat("Sun Intensity", &m_SunIntensity, 0.0f, 20.0f);
-		sunChanged |= uiManager.ColorEdit3("Dir Color", &m_SunColor.x);
-		if (sunChanged)
-		{
-			m_Light.Diffuse = m_SunColor * m_SunIntensity;
-			m_SceneRenderer->SetDirectionalLight(m_Light);
-		}
-		uiManager.Separator();
-		uiManager.Text("Point Lights (4x + %d small)", m_SmallLightCount);
-
-		auto rebuildPointLights = [&]()
-		{
-			m_SceneRenderer->ClearPointLights();
-			for (int i = 0; i < 4; ++i)
-			{
-				VizEngine::PointLight pl;
-				pl.Position = m_PBRLightPositions[i];
-				pl.Diffuse  = m_PBRLightColors[i];
-				m_SceneRenderer->AddPointLight(pl);
-			}
-
-			// Chapter 46: many small lights spread over the ground in a spiral
-			for (int i = 0; i < m_SmallLightCount; ++i)
-			{
-				const float t = (i + 0.5f) / static_cast<float>(m_SmallLightCount);
-				const float angle = i * 2.39996f;  // Golden angle: even spacing
-				const float radius = 12.0f * std::sqrt(t);
-
-				VizEngine::PointLight pl;
-				pl.Position = glm::vec3(radius * std::cos(angle), -0.5f, radius * std::sin(angle));
-				pl.Diffuse  = 2.0f * (0.5f + 0.5f * glm::cos(glm::vec3(0.0f, 2.1f, 4.2f) + i * 1.7f));
-				pl.Range    = m_SmallLightRange;
-				m_SceneRenderer->AddPointLight(pl);
-			}
-		};
+		auto& registry = m_Scene.GetRegistry();
 
-		if (uiManager.SliderFloat("Intensity", &m_PBRLightIntensity, 0.0f, 100.0f))
+		// The renderer reads the lights from the scene every frame, so it is enough to change them here
+		for (auto [entity, sun] : registry.view<VizEngine::DirectionalLight>().each())
 		{
-			for (int i = 0; i < 4; ++i)
-				m_PBRLightColors[i] = m_PBRLightColor * m_PBRLightIntensity;
-			rebuildPointLights();
+			uiManager.Text("Directional Light");
+			uiManager.DragFloat3("Direction", &sun.Direction.x, 0.01f, -1.0f, 1.0f);
+			bool sunChanged = uiManager.SliderFloat("Sun Intensity", &m_SunIntensity, 0.0f, 20.0f);
+			sunChanged |= uiManager.ColorEdit3("Dir Color", &m_SunColor.x);
+			if (sunChanged)
+				sun.Diffuse = m_SunColor * m_SunIntensity;
+			uiManager.Separator();
 		}
-		if (uiManager.ColorEdit3("Point Color", &m_PBRLightColor.x))
+
+		uiManager.Text("All main lights (%zu)", registry.view<MainLight>().size());
+		bool lightsChanged = uiManager.SliderFloat("Intensity", &m_PBRLightIntensity, 0.0f, 100.0f);
+		lightsChanged |= uiManager.ColorEdit3("Point Color", &m_PBRLightColor.x);
+		if (lightsChanged)
 		{
-			for (int i = 0; i < 4; ++i)
-				m_PBRLightColors[i] = m_PBRLightColor * m_PBRLightIntensity;
-			rebuildPointLights();
+			for (auto [entity, light] : registry.view<VizEngine::PointLight, MainLight>().each())
+				light.Diffuse = m_PBRLightColor * m_PBRLightIntensity;
 		}
+		uiManager.Separator();
 
 		bool smallLightsChanged = uiManager.SliderInt("Small Lights", &m_SmallLightCount, 0, 1024);
 		smallLightsChanged |= uiManager.SliderFloat("Small Light Range", &m_SmallLightRange, 0.5f, 10.0f);
 		if (smallLightsChanged)
-			rebuildPointLights();
+			UpdateSmallLights();
 	}
 
 	void DrawSceneControls(VizEngine::UIManager& uiManager)
```

`rebuildPointLights` is gone. We change the light, and the next frame shows it. The loop around the controls of the sun has a second purpose: if you delete the sun, its sliders disappear.

The panel for the selected entity gets two more parts:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	{
 		auto& registry = m_Scene.GetRegistry();
 
+		// Everything with a Name, also lights (Chapter 52)
 		auto objects = registry.view<VizEngine::Name>();
 		uiManager.Text("Entities (%zu)", objects.size());
 		uiManager.Separator();
...
 			uiManager.Checkbox("Double-Sided", &object->Surface.DoubleSided);
 		}
 
-		// Spin and Hover change a Transform. Instances have none
+		if (auto* light = registry.try_get<VizEngine::PointLight>(entity))
+		{
+			uiManager.Separator();
+			uiManager.Text("Point Light");
+			uiManager.DragFloat3("Light Color", &light->Diffuse.x, 0.05f, 0.0f, 100.0f);  // Not ColorEdit3, which stops at 1
+			uiManager.SliderFloat("Range", &light->Range, 0.0f, 50.0f);
+			uiManager.Text("Range 0: from the brightness");
+		}
+
+		if (auto* sun = registry.try_get<VizEngine::DirectionalLight>(entity))
+		{
+			uiManager.Separator();
+			uiManager.Text("Directional Light");
+			uiManager.DragFloat3("Direction", &sun->Direction.x, 0.01f, -1.0f, 1.0f);
+		}
+
+		// Spin and Hover change a Transform. Instances and the sun have none
 		if (registry.all_of<VizEngine::Transform>(entity))
 		{
 			uiManager.Separator();
```

`ColorEdit3` would limit each channel to 1 as soon as you edit it. Our lights are brighter than that, so the color of a light uses `DragFloat3`, as **Emissive** does.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			uiManager.EndSection();
 		};
 
-		show("Shadow map", m_SceneRenderer->GetShadowPass()->GetShadowMap());
+		// Without a sun, the shadow map is the one of an earlier frame
+		if (m_SceneRenderer->GetLightManager()->HasDirectionalLight())
+			show("Shadow map", m_SceneRenderer->GetShadowPass()->GetShadowMap());
 		// Negative components show black. Deferred has its own normals, see below
 		if (m_SceneRenderer->GetRenderPathType() != VizEngine::RenderPathType::Deferred)
 			show("World normals", m_SceneRenderer->GetDepthPrepass()->GetNormalTexture());
...
 	// =========================================================================
 	// Systems (Chapter 51)
 	// =========================================================================
-	// Each one visits the entities that have all the components in its view, in no special order
+	// Each one visits the entities that have all the components in its view, in no special order.
+	// They only ask for a Transform, so they also move lights (Chapter 52)
 	void UpdateSpin(float deltaTime)
 	{
 		for (auto [entity, transform, spin] : m_Scene.GetRegistry().view<VizEngine::Transform, Spin>().each())
...
 	// Scene
 	VizEngine::Scene m_Scene;
 	VizEngine::Camera m_Camera;
-	VizEngine::DirectionalLight m_Light;
-
-	// Point lights (Chapter 37)
-	glm::vec3 m_PBRLightPositions[4] = {
-		glm::vec3(-10.0f,  10.0f, 10.0f),
-		glm::vec3( 10.0f,  10.0f, 10.0f),
-		glm::vec3(-10.0f, -10.0f, 10.0f),
-		glm::vec3( 10.0f, -10.0f, 10.0f)
-	};
-	glm::vec3 m_PBRLightColors[4] = {  // = color * intensity
-		glm::vec3(3.0f), glm::vec3(3.0f), glm::vec3(3.0f), glm::vec3(3.0f)
-	};
+
+	// Point lights (Chapter 37): Diffuse = color * intensity
 	float m_PBRLightIntensity = 3.0f;
 	int m_SmallLightCount = 0;         // Chapter 46: stress test for Forward+
 	float m_SmallLightRange = 2.5f;
 	glm::vec3 m_PBRLightColor = glm::vec3(1.0f);
 
-	// Directional light: m_Light.Diffuse = color * intensity
+	// Directional light: Diffuse = color * intensity
 	glm::vec3 m_SunColor = glm::vec3(1.0f, 1.0f, 0.94f);
 	float m_SunIntensity = 4.0f;
 
```

Without a sun, the shadow pass does not run. Its texture still holds the last map, so we hide that view.

Build and run. The picture is the same, but the list has five new entries. Select **Light 1** and move it.

> [!NOTE]
> The lights are added up in a different order now, because the view starts with the newest. Adding numbers with a limited precision in another order can change the last digit. With 1024 small lights in the Deferred path, 2 pixels of 1280 x 720 differed by 1 of 255 from the old program. In the 23 other cases that we compared, not one pixel was different.

---

## Step 6: The Camera as an Entity

A camera needs a position, a direction and a lens. The first two are a `Transform`.

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Components.h
-// Chapter 52: Core Components — the parts that SceneObject was made of.
+// Chapter 52: Core Components — the parts that SceneObject was made of, and the lens of a camera.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.
 
 #pragma once
...
 		std::shared_ptr<VertexBuffer> Matrices;
 	};
 
+	// What a camera needs besides a Transform
+	struct CameraLens
+	{
+		float FOV = 45.0f;  // Vertical, in degrees
+		float NearPlane = 0.1f;
+		float FarPlane = 100.0f;
+	};
+
 	// Without data: it only matters whether an entity has it.
 	// The renderer leaves out meshes and lights that are disabled
 	struct Disabled {};
```

There is no aspect ratio in `CameraLens`. It belongs to the window, not to the camera.

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Scene.h
 // Chapter 51: ECS with EnTT — an entt::registry replaces the vector, handles replace indices.
-// Chapter 52: Core Components — entities are built from small components.
+// Chapter 52: Core Components — entities are built from small components. The scene has cameras.
 
 #pragma once
 
 #include "VizEngine/Core.h"
 #include "Components.h"
+#include "Camera.h"
 #include "Transform.h"
...
         entt::registry& GetRegistry() { return m_Registry; }
         const entt::registry& GetRegistry() const { return m_Registry; }
 
+        // The camera that a Transform and a CameraLens describe, for this frame (Chapter 52).
+        // Without one of them it is a default camera. A camera has no roll and no scale
+        Camera GetCamera(entt::entity entity, float aspectRatio) const;
 
     private:
         entt::registry m_Registry;
```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
 
 #include "Scene.h"
+#include <cmath>
 
 namespace VizEngine
 {
...
             m_Registry.emplace_or_replace<Disabled>(entity);
     }
 
+    Camera Scene::GetCamera(entt::entity entity, float aspectRatio) const
+    {
+        // A minimized window has the size 0x0, which gives no usable ratio
+        if (!std::isfinite(aspectRatio) || aspectRatio <= 0.0f)
+            aspectRatio = 1.0f;
+
+        if (!m_Registry.valid(entity) || !m_Registry.all_of<Transform, CameraLens>(entity))
+            return Camera(45.0f, aspectRatio);
+
+        const auto& transform = m_Registry.get<Transform>(entity);
+        const auto& lens = m_Registry.get<CameraLens>(entity);
+
+        Camera camera(lens.FOV, aspectRatio, lens.NearPlane, lens.FarPlane);
+        camera.SetPosition(transform.Position);
+
+        // A positive pitch looks up, a positive rotation around x turns +Z down.
+        // Straight up or down the camera would not know where its right side is
+        camera.SetRotation(glm::clamp(-transform.Rotation.x, -1.5f, 1.5f), transform.Rotation.y);
+        return camera;
+    }
+
     void Scene::Clear()
     {
         // Not m_Registry = {}: a new registry would count from the start, and old handles would seem valid again
```

**Why the minus?** In `Camera`, a positive pitch looks up. In a `Transform`, a positive rotation around x turns the z axis down. Our camera looks along +Z, so the two have opposite signs. The order of the rotations is the same in both, so nothing else has to be converted.

**Why the limit of 1.5?** That is about 86 degrees. The mouse look already had this limit, but now you can also type 90 into the panel. If a camera looks straight up, its forward direction and the up direction of the world are the same line, and the picture flips.

**Why a check for the aspect ratio?** When you minimize the window, its size is 0 x 0, and 0 / 0 is not a number. `glm::perspective()` stops a debug build with an assertion then. Until now the aspect ratio was only set when the window had a size.

`GetCamera()` makes a new camera in every frame. The constructor writes a line into the log, which was fine for the one camera of **Chapter 14**. Now it would fill the log, so it has to go.

**Update `VizEngine/src/VizEngine/Core/Camera.cpp`:**

```diff
     {
         RecalculateViewMatrix();
         RecalculateProjectionMatrix();
-        VP_CORE_TRACE("Camera created: FOV={}, Aspect={}", m_FOV, m_AspectRatio);
     }
 
     void Camera::SetPosition(const glm::vec3& position)
```

> [!NOTE]
> glTF and most editors define that a camera looks along -Z. Ours looks along +Z, as it has since **Chapter 14**. This also means that the right side of the camera is the -X axis of its `Transform`.

### Moving the camera

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
 		// Camera
 		// =========================================================================
-		m_Camera = VizEngine::Camera(45.0f, 1280.0f / 720.0f, 0.1f, 100.0f);
-		m_Camera.SetPosition(glm::vec3(0.0f, 6.0f, -15.0f));
-		m_Camera.SetRotation(-0.3f, 0.0f);  // Look slightly down, in radians
+		m_CameraEntity = m_Scene.Create("Camera");
+		registry.emplace<VizEngine::CameraLens>(m_CameraEntity);
+		auto& cameraTransform = registry.emplace<VizEngine::Transform>(m_CameraEntity);
+		cameraTransform.Position = glm::vec3(0.0f, 6.0f, -15.0f);
+		cameraTransform.Rotation.x = 0.3f;  // Look slightly down, in radians
 
 		// =========================================================================
 		// Load Assets
...
 		// =========================================================================
 		if (m_SceneRenderer)
 		{
-			m_SceneRenderer->Render(m_Scene, m_Camera, renderer);
+			VizEngine::Camera camera = m_Scene.GetCamera(m_CameraEntity, GetAspectRatio());
+			m_SceneRenderer->Render(m_Scene, camera, renderer);
 		}
 	}
 
...
 	{
 		VizEngine::EventDispatcher dispatcher(e);
 
-		// Handle window resize - update camera and track dimensions
+		// Handle window resize. The camera asks for the size every frame
 		dispatcher.Dispatch<VizEngine::WindowResizeEvent>(
 			[this](VizEngine::WindowResizeEvent& event) {
 				m_WindowWidth = event.GetWidth();
...
 
 				if (m_WindowWidth > 0 && m_WindowHeight > 0)
 				{
-					float aspect = static_cast<float>(m_WindowWidth)
-					             / static_cast<float>(m_WindowHeight);
-					m_Camera.SetAspectRatio(aspect);
-
 					// Delegate resize to SceneRenderer
 					if (m_SceneRenderer)
 						m_SceneRenderer->OnResize(m_WindowWidth, m_WindowHeight);
...
 	// =========================================================================
 	// Helpers
 	// =========================================================================
+	// For the camera. 0 / 0 while the window is minimized, which Scene::GetCamera() accepts
+	float GetAspectRatio() const
+	{
+		return static_cast<float>(m_WindowWidth) / static_cast<float>(m_WindowHeight);
+	}
+
 	// Load a set of maps from the glTF sample models
 	static VizEngine::Material LoadTextureSet(const std::string& color, const std::string& normal, const std::string& orm)
 	{
...
 
 	// Scene
 	VizEngine::Scene m_Scene;
-	VizEngine::Camera m_Camera;
+	entt::entity m_CameraEntity = entt::null;  // Chapter 52
 
 	// Point lights (Chapter 37): Diffuse = color * intensity
 	float m_PBRLightIntensity = 3.0f;
```

The resize event does not have to know the camera any more. The aspect ratio is calculated from the size of the window in each frame.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
 		// Camera Controller
 		// =========================================================================
+		// Move a camera of this frame, then write it back to its components (Chapter 52)
+		auto& registry = m_Scene.GetRegistry();
+		VizEngine::Camera camera = m_Scene.GetCamera(m_CameraEntity, GetAspectRatio());
+
 		// Input is polled, so ask whether ImGui uses it (Chapter 26)
 		auto& uiManager = VizEngine::Engine::Get().GetUIManager();
 
 		float speed = m_MoveSpeed * deltaTime;
 		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::LeftShift))
 			speed *= m_SprintMultiplier;
 		if (uiManager.WantsKeyboard())
 			speed = 0.0f;  // The keys belong to a panel
 
 		// WASD movement
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::W)) m_Camera.MoveForward(speed);
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::S)) m_Camera.MoveForward(-speed);
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::A)) m_Camera.MoveRight(-speed);
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::D)) m_Camera.MoveRight(speed);
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::E)) m_Camera.MoveUp(speed);
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::Q)) m_Camera.MoveUp(-speed);
+		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::W)) camera.MoveForward(speed);
+		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::S)) camera.MoveForward(-speed);
+		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::A)) camera.MoveRight(-speed);
+		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::D)) camera.MoveRight(speed);
+		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::E)) camera.MoveUp(speed);
+		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::Q)) camera.MoveUp(-speed);
 
 		// Mouse look (hold right mouse button)
 		if (!uiManager.WantsMouse() && VizEngine::Input::IsMouseButtonHeld(VizEngine::MouseCode::Right))
 		{
 			glm::vec2 delta = VizEngine::Input::GetMouseDelta();
-			float yaw = m_Camera.GetYaw() - delta.x * m_LookSensitivity;
-			float pitch = m_Camera.GetPitch() - delta.y * m_LookSensitivity;
+			float yaw = camera.GetYaw() - delta.x * m_LookSensitivity;
+			float pitch = camera.GetPitch() - delta.y * m_LookSensitivity;
 			pitch = glm::clamp(pitch, -1.5f, 1.5f);
-			m_Camera.SetRotation(pitch, yaw);
+			camera.SetRotation(pitch, yaw);
 		}
 
 		// Scroll zoom
 		float scroll = uiManager.WantsMouse() ? 0.0f : VizEngine::Input::GetScrollDelta();
 		if (scroll != 0.0f)
 		{
-			float fov = m_Camera.GetFOV() - scroll * 2.0f;
-			m_Camera.SetFOV(glm::clamp(fov, 10.0f, 90.0f));
+			float fov = camera.GetFOV() - scroll * 2.0f;
+			camera.SetFOV(glm::clamp(fov, 10.0f, 90.0f));
+		}
+
+		if (registry.valid(m_CameraEntity))
+		{
+			auto& transform = registry.get<VizEngine::Transform>(m_CameraEntity);
+			transform.Position = camera.GetPosition();
+			transform.Rotation.x = -camera.GetPitch();  // Same sign as in Scene::GetCamera()
+			transform.Rotation.y = camera.GetYaw();
+			registry.get<VizEngine::CameraLens>(m_CameraEntity).FOV = camera.GetFOV();
 		}
 
 		// =========================================================================
```

The code for the keys and the mouse does not change, except for the name. `Camera` knows how to move forward and to the side, and we do not want to write that again. So we build a camera, move it, and write the result back to the components.

The check for `valid()` is for `m_Scene.Clear()`, which also removes the camera. `GetCamera()` returns a default camera in that case, so there is still a picture.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	{
 		auto& registry = m_Scene.GetRegistry();
 
-		// Everything with a Name, also lights (Chapter 52)
+		// Everything with a Name, also lights and the camera (Chapter 52)
 		auto objects = registry.view<VizEngine::Name>();
 		uiManager.Text("Entities (%zu)", objects.size());
 		uiManager.Separator();
...
 	void DrawSelectedObject(VizEngine::UIManager& uiManager, entt::entity entity)
 	{
 		auto& registry = m_Scene.GetRegistry();
+		const bool isCamera = entity == m_CameraEntity;
 
 		uiManager.Text("Selected: %s", registry.get<VizEngine::Name>(entity).Value.c_str());
 
+		// We always need a camera, so it cannot be switched off or deleted
 		bool active = m_Scene.IsEnabled(entity);
-		if (uiManager.Checkbox("Active", &active))
+		if (!isCamera && uiManager.Checkbox("Active", &active))
 			m_Scene.SetEnabled(entity, active);
 
 		if (auto* transform = registry.try_get<VizEngine::Transform>(entity))
...
 			uiManager.DragFloat3("Direction", &sun->Direction.x, 0.01f, -1.0f, 1.0f);
 		}
 
+		if (auto* lens = registry.try_get<VizEngine::CameraLens>(entity))
+		{
+			uiManager.Separator();
+			uiManager.Text("Camera");
+			uiManager.SliderFloat("Field of View", &lens->FOV, 10.0f, 90.0f);
+		}
+
 		// Spin and Hover change a Transform. Instances and the sun have none
 		if (registry.all_of<VizEngine::Transform>(entity))
 		{
...
 			DrawComponents(uiManager, entity);
 		}
 
+		if (isCamera) return;
+
 		uiManager.Separator();
 		if (uiManager.Button("Delete Object"))
 		{
...
 		uiManager.Separator();
 
 		uiManager.Text("Camera");
-		glm::vec3 camPos = m_Camera.GetPosition();
-		if (uiManager.DragFloat3("Camera Pos", &camPos.x, 0.1f))
-		{
-			m_Camera.SetPosition(camPos);
-		}
+		if (registry.valid(m_CameraEntity))
+			uiManager.DragFloat3("Camera Pos", &registry.get<VizEngine::Transform>(m_CameraEntity).Position.x, 0.1f);
 		uiManager.Separator();
 
 		uiManager.Text("Normal Mapping");
...
 	// Systems (Chapter 51)
 	// =========================================================================
 	// Each one visits the entities that have all the components in its view, in no special order.
-	// They only ask for a Transform, so they also move lights (Chapter 52)
+	// They only ask for a Transform, so they also move lights and cameras (Chapter 52)
 	void UpdateSpin(float deltaTime)
 	{
 		for (auto [entity, transform, spin] : m_Scene.GetRegistry().view<VizEngine::Transform, Spin>().each())
```

The camera has no checkbox **Active** and no button to delete it. Everything else works by itself: it has a `Transform`, so the panel shows its position and rotation, and also `Spin` and `Hover`.

Build and run. The picture is the same again. Fly around, then select **Camera** in the list and look at the numbers while you hold the right mouse button.

---

## Step 7: The Lamp

Three times the picture stayed the same. Here is something new:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// Chapter 42c: Cut-out leaves in a glass vase
 		// =========================================================================
 		CreateVase();
+
+		// =========================================================================
+		// Chapter 52: An object that is also a light
+		// =========================================================================
+		CreateLamp();
 	}
 
 	void OnUpdate(float deltaTime) override
...
 		registry.get<VizEngine::MeshRenderer>(vaseEntity).Surface = model->GetMaterialForMesh(1);
 	}
 
+	// Chapter 52: a sphere that glows, lights its surroundings and hovers, all on one entity
+	void CreateLamp()
+	{
+		auto& registry = m_Scene.GetRegistry();
+		const glm::vec3 color(1.0f, 0.3f, 0.05f);
+
+		const entt::entity lamp = m_Scene.Add(m_SphereMesh, "Lamp");
+		auto& transform = registry.get<VizEngine::Transform>(lamp);
+		transform.Position = glm::vec3(0.0f, -0.6f, -6.0f);
+		transform.Scale = glm::vec3(0.2f);
+
+		// The light sits inside the sphere, where it cannot light the surface. Emission does that,
+		// but weaker than the light, or the sphere would look white
+		auto& surface = registry.get<VizEngine::MeshRenderer>(lamp).Surface;
+		surface.BaseColor = glm::vec4(0.0f, 0.0f, 0.0f, 1.0f);
+		surface.EmissiveFactor = color * 2.0f;
+
+		auto& light = registry.emplace<VizEngine::PointLight>(lamp);
+		light.Diffuse = color * 20.0f;
+		light.Range = 8.0f;
+
+		registry.emplace<Hover>(lamp).Height = 1.5f;
+	}
+
 	// Create a grid of instanced cubes
 	void SetupInstancingDemo()
 	{
```

This function has no new idea in it, and that is the point. The lamp is a sphere because it has a `MeshRenderer`. It shines because it has a `PointLight`. It moves because it has `Hover`. `UpdateHover()` is still the function from **Chapter 51**, and it does not know that it moves a light.

**The surface of the sphere** is a small trick. A point light has no size, and ours sits in the center of the sphere. From there it would light the inside, so the outside stays dark. We make the surface emit light (**Chapter 42b**) in the same color. It is only an effect for the eye: the emission does not light anything else, and the `PointLight` cannot be seen itself.

**`Range`** is set on purpose. Without it, the engine calculates the range from the brightness, and for this lamp that is about 250 units. Forward+ and Deferred would then test the lamp in every tile of the window (**Chapter 46**).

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

1. **Watch the lamp.** It rises by one and a half units and comes back. The orange light on the marble gets wider as the lamp rises. The bottle and the gold sphere are lit from lower down or higher up, and you can see it in their highlights.

   | Low | High |
   |---|---|
   | ![A small glowing sphere just above the marble floor. The floor around it, the bottle and the gold sphere have a warm orange tint](../images/52-lamp-low.png) | ![The glowing sphere hangs in front of the duck. The warm tint covers more of the floor, and the shadow of the lamp lies below it](../images/52-lamp-high.png) |

2. **Look at the list** in **Scene Objects**. It says **Entities (17)**, and the sun, four lights and the camera are part of it.

   ![The list Entities (17): Ground, Pyramid, Cube, Duck, Water Bottle, Sphere, Glass Pane, Sun, Light 1 to 4, Camera, Instanced Cubes, Flowers, Vase, Lamp](../images/52-list.png)

3. **Select Lamp, then Sun.** The panel shows a different set of parts for each. In these pictures it is scrolled to the selected entity.

   | Lamp | Sun |
   |---|---|
   | ![The panel for Lamp with the parts Transform, Material, Point Light and Components, where Hover is on](../images/52-panel-lamp.png) | ![The panel for Sun has only one part, Directional Light with a direction. The buttons for all entities follow directly below it](../images/52-panel-sun.png) |

4. **Switch off Active** for the lamp. The sphere and its light disappear together, because both views exclude `Disabled`.

   ![The same place without the lamp. The marble floor has its normal color](../images/52-lamp-off.png)

5. **Switch off the sun.** Its light and all shadows are gone in all three render paths. Only the point lights and the environment are left. Switch it on again.
6. **Select Light 1 and switch Hover on.** Its **Position** goes up and down. The effect on the picture is small, because the light is far away. You have not written any code for this.
7. **Select Camera and switch Hover on.** The whole picture goes up and down. Switch it off again.
8. **Minimize the window and restore it.** The program continues.
9. **Raise Small Lights** in **Lighting** to 300 and lower it again. The number of entities in the list does not change, because the small lights have no `Name`.

---

## Limits of the Method

- **It is not faster.** The passes read smaller components now, but there are only a few objects. We made this change for the combinations, not for speed.
- **Two objects cannot share a material.** Each `MeshRenderer` has its own copy. If you want to change all wicker cubes, you have to change each of them.
- **`Disabled` works only where a view excludes it.** `Spin` and `Hover` keep running on a disabled entity. That is what we want here, but you have to know it.
- **`Disabled` switches off the whole entity.** You cannot switch off the light of the lamp and keep the sphere, except by setting its color to black or by removing the `PointLight`.
- **The lamp throws no shadows.** Our shadow map belongs to the sun. The dark spot below the lamp is the shadow of the sphere in the light of the sun.
- **There is one sun.** You can create more, but only one of them counts.
- **A camera ignores roll and scale.** `Rotation.z` and `Scale` can be set in the panel, but they do nothing.
- **An entity has one mesh and one material.** A model with more of them needs more entities. The vase and its flowers are two, and nothing holds them together.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| A light does nothing, and there is no message | The entity has a `PointLight`, but no `Transform`. The view skips it | Add a `Transform` |
| CMake: "Cannot find source file", `SceneObject.h` | The file is deleted, but still in the list | Remove it from `VizEngine/CMakeLists.txt` |
| An object that is switched off still throws a shadow | One view does not exclude `Disabled` | Add it to `entt::exclude` |
| Instances are all at one place, or do not appear | The buffer was never linked to the mesh. `Instances` does not do that | Call `LinkInstanceBuffer()` on the vertex array of the mesh |
| Instances at random places, or a crash in the driver | `Count` is larger than the number of matrices in the buffer | Use the same variable for both |
| Up and down are swapped for the camera | `Rotation.x` and the pitch have opposite signs | Use the minus in both directions, when you read and when you write |
| Assertion in `matrix_clip_space.inl` when the window is minimized | The aspect ratio is 0 / 0 | Check it before you build the camera |
| A bright light becomes dark when you touch its color | `ColorEdit3` limits each channel to 1 | Use `DragFloat3` |

---

## Milestone

**Chapter 52 Complete — Core Components**

At this point, your engine has:

**Small components** instead of one large struct: `Name`, `Transform`, `MeshRenderer`, `Instances`, `PointLight`, `DirectionalLight` and `CameraLens`.

**One way to switch anything off**, with a component that has no data.

**Lights and a camera in the scene**, which the renderer reads in every frame.

**A panel that follows the components**, and does not need to know what kind of object it shows.

---

## Exercises

1. **Only the light.** Switch off the light of the lamp while its sphere stays visible. Give `PointLight` a field for it, and find every place that has to respect it. *Check:* the light disappears in all three render paths.
2. **Should it stand still?** `Spin` and `Hover` keep running on an entity that is switched off. Change that for one of them, with `entt::exclude`. *Check:* switch an object off for a few seconds, and on again. Where is it? Think of one case in a game where you want this, and one where you do not.

---

## What's Next

Every entity stands alone. The vase and its flowers are two of them, and if you move the vase, the flowers stay behind. And our systems run in an order that we wrote by hand, although nothing says which order is right.

**Chapter 53: Systems Architecture** connects entities as parent and child, and puts the systems in order.

> **Next:** [Chapter 53: Systems Architecture](53_SystemsArchitecture.md)

> **Previous:** [Chapter 51: ECS with EnTT](51_ECSWithEnTT.md)

> **Index:** [Table of Contents](INDEX.md)
