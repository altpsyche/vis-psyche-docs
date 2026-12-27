\newpage

# Chapter 53: Systems Architecture

In **Chapter 52**, we built entities from small components. But each entity still stands alone. In this chapter we connect them as parent and child: move the vase and its flowers come with it, hang the lamp on an invisible pivot and it circles the gold sphere. For this we need a new system, and with it a question that we could ignore until now: in which order do systems have to run?

---

## Introduction

Run the Sandbox, select **Vase** and drag its **Position**. The glass moves. The flowers stay where they were.

![A glass vase stands next to its flowers, which hang in the air without it](../images/53-vase-alone.png)

They are two entities, because an entity has one mesh and one material. `CreateVase()` puts them at the same place, but this is only a coincidence of numbers. Nothing in the scene says that they belong together.

You could write a system that copies the position of the vase to the flowers. Then you need one that turns them, one that scales them, and one for everything else that should follow something. There is a simpler view: the flowers do not have a place in the *world* at all. They have a place in the *vase*.

**This chapter's solution** has two parts:

- **A `Transform` is relative to a parent.** The parent can have a parent too, so the scene becomes a tree. An entity without a parent works as before.
- **One system calculates where everything is in the world.** It writes a matrix for each entity, once per frame. The passes, the lights and the camera read this result and do not know that there is a tree.

---

## What We're Building

| Class / File | Description |
|---|---|
| **Transform** update | `FromMatrix()`, the opposite of `GetModelMatrix()`, and a comparison. |
| **Components.h** update | `Hierarchy`, `WorldTransform` and `Inactive`. |
| **Scene** update | `SetParent()` and functions to walk through the tree, `UpdateWorldTransforms()`, and `Add()` for a whole model. |
| All passes, **LightManager** update | Read `WorldTransform` and `Inactive`. |
| **Camera** update | Takes a world matrix, so it can follow a parent. |
| **Model** update | Reads the nodes of a glTF file. |
| **SandboxApp** update | Systems in a fixed order, a tree of entities, a choice for the parent, a circling lamp. |

---

## Background

### From local to world

The model matrix of an entity moves a vertex from the space of its mesh into the space of its parent. The matrix of the parent moves it from there into the next space, until there is no parent left:

$$
M_{world} = M_{parent\,world} \cdot M_{local}
$$

In words: the vertex is first placed by the entity itself, and then by everything above it. As always with matrices, the one on the right acts first.

One line is enough for a tree of any depth, because the world matrix of the parent already contains everything above it. It has one condition: **the parent must be calculated before the child**.

### Who runs first?

The same condition applies to whole systems. `Hover` changes a `Transform`. The world matrices are calculated from it. The shadow pass, the lights and the camera use the result:

```mermaid
flowchart LR
    Input[Input<br/>UpdateCamera] --> Animation[Animation<br/>UpdateSpin, UpdateHover]
    Animation --> World[World transforms<br/>UpdateWorldTransforms]
    World --> Render[Rendering<br/>SceneRenderer]
```

If you calculate the matrices before the animation, there is no error message. Everything is drawn where it was one frame ago. At 60 frames per second you hardly see it, and this makes it a bad kind of mistake.

The rule for the order is short: **who writes data runs before who reads it**. To place a new system, look at what it reads and what it writes.

Large engines have a scheduler that finds the order by itself. We have four systems, and we write four lines, one below the other. You can read the order in the code.

> [!NOTE]
> The last box is a system too. The passes of `SceneRenderer` go through views of components, just like `UpdateSpin()`. We do not need a new class with the name "render system".

---

## Step 1: Parents and Children

### Back from a matrix

When you attach an object in the panel, it should stay where it is. So its `Transform` has to change: we know the matrix that it must have, and we need the position, rotation and scale for it.

**Update `VizEngine/src/VizEngine/Core/Transform.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Transform.h
+// Chapter 53: Systems Architecture — relative to the parent. FromMatrix() and a comparison.
 
 #pragma once
 
 #include "VizEngine/Core.h"
 #include "glm.hpp"
 #include "gtc/matrix_transform.hpp"
+#include <cmath>
 
 namespace VizEngine
 {
...
         {
             return glm::degrees(Rotation);
         }
+
+        // The opposite of GetModelMatrix() (Chapter 53).
+        // A Transform cannot store shear, which a turned object below an unevenly scaled parent has
+        static Transform FromMatrix(const glm::mat4& matrix)
+        {
+            Transform result;
+            result.Position = glm::vec3(matrix[3]);
+
+            // Each column is an axis of the object. Its length is the scale
+            glm::mat3 axes(matrix);
+            result.Scale = glm::vec3(glm::length(axes[0]), glm::length(axes[1]), glm::length(axes[2]));
+            if (glm::determinant(axes) < 0.0f)
+                result.Scale.x = -result.Scale.x;  // Mirrored
+            if (result.Scale.x == 0.0f || result.Scale.y == 0.0f || result.Scale.z == 0.0f)
+                return result;  // A flat object has no rotation that we could read
+
+            for (int i = 0; i < 3; i++)
+                axes[i] /= result.Scale[i];
+
+            // The z axis shows yaw and pitch. The other two show the roll
+            const float cosPitch = glm::length(glm::vec2(axes[2].x, axes[2].z));
+            result.Rotation.x = std::atan2(-axes[2].y, cosPitch);
+            if (cosPitch > 1e-4f)
+            {
+                result.Rotation.y = std::atan2(axes[2].x, axes[2].z);
+                result.Rotation.z = std::atan2(axes[0].y, axes[1].y);
+            }
+            else
+            {
+                // Straight up or down, yaw and roll turn around the same axis. Give it all to yaw
+                result.Rotation.y = std::atan2(-axes[0].z, axes[0].x);
+            }
+            return result;
+        }
+
+        bool operator==(const Transform&) const = default;
     };
 
 }  // namespace VizEngine
```

**The columns of the matrix** are the axes of the object, as seen by its parent. **Position** is the last column. **Scale** is the length of the first three. When we divide by it, only the rotation is left.

**A negative determinant** means that the object is mirrored. The lengths cannot show this, because a length is never negative. We give the minus to x. This may not be the axis that was mirrored first, but together with the rotation the result is the same matrix.

**The angles** follow from our order of rotations: roll, then pitch, then yaw. Roll turns around the z axis and leaves that axis where it is. So the direction of z depends only on pitch and yaw, and we can read both from it.

**Straight up or down** is a special case. There, yaw and roll turn the object around the same line, and no one can tell how much came from which. We give everything to yaw. This is not a rare case: the glass of our vase is turned by exactly 90 degrees around x.

**The comparison** `operator==` with `= default` compares all three fields. C++20 also makes `!=` from it. We need it in Step 2.

### The component

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Components.h
 // Chapter 52: Core Components — the parts that SceneObject was made of, and the lens of a camera.
+// Chapter 53: Systems Architecture — Hierarchy.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.
 
 #pragma once
...
 #include "VizEngine/Core/Material.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/OpenGL/VertexBuffer.h"
+#include <entt/entity/entity.hpp>
 #include <memory>
 #include <string>
 
...
 	// Without data: it only matters whether an entity has it.
 	// The renderer leaves out meshes and lights that are disabled
 	struct Disabled {};
+
+	// Connects an entity with its parent and its children (Chapter 53).
+	// Only Scene::SetParent() writes it, because each link has a counterpart in another entity
+	struct Hierarchy
+	{
+		entt::entity Parent = entt::null;
+		entt::entity FirstChild = entt::null;
+		entt::entity LastChild = entt::null;
+		entt::entity Previous = entt::null;  // The children of one parent form a list
+		entt::entity Next = entt::null;
+	};
 }
```

A child must know its parent. That alone would describe the whole tree. But then the question "who are my children?" means a search through all entities, and we ask it for every line of the list in the panel, and for every delete. So a parent also knows its first and its last child, and the children know their neighbors.

Why not a `std::vector` of children? It would work. But each parent would then own memory of its own somewhere on the heap, and to remove a child you would have to search for it. With links, both are a few assignments, no matter how many children there are.

The price is that each fact now exists twice. If the parent of the flowers is the vase, the flowers must also be in the list of the vase. **Chapter 52** warned about exactly this. We keep it under control by letting only one place write the links.

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Scene.h
 // Chapter 51: ECS with EnTT — an entt::registry replaces the vector, handles replace indices.
 // Chapter 52: Core Components — entities are built from small components. The scene has cameras.
+// Chapter 53: Systems Architecture — parents and children.
 
 #pragma once
 
...
 #include <entt/entity/registry.hpp>
 #include <memory>
 #include <string>
+#include <vector>
 
 namespace VizEngine
 {
...
     class VizEngine_API Scene
     {
     public:
-        Scene() = default;
+        Scene();
         ~Scene() = default;
 
         // Prevent copying
...
         // Add an entity with a Transform and a MeshRenderer. The handle stays correct when other entities are removed
         entt::entity Add(std::shared_ptr<Mesh> mesh, const std::string& name = "Object");
 
-        // Remove an entity with all its components. Does nothing if it is already gone
+        // Remove an entity and everything below it (Chapter 53). Does nothing if it is already gone
         void Remove(entt::entity entity);
         void Clear();
 
...
         void SetEnabled(entt::entity entity, bool enabled);
         bool IsEnabled(entt::entity entity) const { return !m_Registry.all_of<Disabled>(entity); }
 
+        // Put an entity below another one, or detach it with entt::null (Chapter 53).
+        // From then on its Transform is relative to the parent. Both need a Transform.
+        // keepWorld true: the entity stays where it is, and its Transform changes.
+        // keepWorld false: its Transform stays, and the entity moves.
+        // Returns false if this is not possible, for example below one of its own children
+        bool SetParent(entt::entity child, entt::entity parent, bool keepWorld = true);
+
+        // entt::null if the entity has no parent
+        entt::entity GetParent(entt::entity entity) const;
+
+        // The entities directly below this one, in the order in which they were attached
+        std::vector<entt::entity> GetChildren(entt::entity entity) const;
+
+        // True if ancestor is the parent of the entity, or the parent of its parent, and so on
+        bool IsBelow(entt::entity entity, entt::entity ancestor) const;
+
         // All entities and their components, for views, get(), emplace() and so on
         entt::registry& GetRegistry() { return m_Registry; }
         const entt::registry& GetRegistry() const { return m_Registry; }
...
         Camera GetCamera(entt::entity entity, float aspectRatio) const;
 
     private:
+        // Where the entity is in the world, calculated from all its parents
+        glm::mat4 ComputeWorldMatrix(entt::entity entity) const;
+
+        // The entity and everything below it. Parents come before their children
+        std::vector<entt::entity> GetBranch(entt::entity entity) const;
+
         entt::registry m_Registry;
     };
 
```

### Taking an entity out

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
 
 namespace VizEngine
 {
+    // Take an entity out of the list of its parent
+    static void Unlink(entt::registry& registry, entt::entity entity)
+    {
+        auto& links = registry.get<Hierarchy>(entity);
+        if (links.Parent == entt::null) return;
+
+        auto& parent = registry.get<Hierarchy>(links.Parent);
+        if (links.Previous != entt::null)
+            registry.get<Hierarchy>(links.Previous).Next = links.Next;
+        else
+            parent.FirstChild = links.Next;
+
+        if (links.Next != entt::null)
+            registry.get<Hierarchy>(links.Next).Previous = links.Previous;
+        else
+            parent.LastChild = links.Previous;
+
+        links.Parent = links.Previous = links.Next = entt::null;
+    }
+
+    // EnTT calls this before a Hierarchy goes away, also when somebody destroys the entity
+    // through the registry. No other entity may keep a link to it
+    static void OnHierarchyDestroyed(entt::registry& registry, entt::entity entity)
+    {
+        Unlink(registry, entity);
+        while (registry.get<Hierarchy>(entity).FirstChild != entt::null)
+            Unlink(registry, registry.get<Hierarchy>(entity).FirstChild);
+    }
+
+    Scene::Scene()
+    {
+        // A free function, not a member: a member would still point to the old scene after a move
+        m_Registry.on_destroy<Hierarchy>().connect<&OnHierarchyDestroyed>();
+    }
+
     entt::entity Scene::Create(const std::string& name)
     {
         const entt::entity entity = m_Registry.create();
```

**`Unlink()`** closes the gap that the entity leaves. Its neighbors now point to each other. If it was the first or the last child, the parent gets a new first or last child.

**`OnHierarchyDestroyed()`** is there because our rule has a hole. The registry is public, and `UpdateSmallLights()` calls `registry.destroy()` directly. If somebody does this with a parent, its children would point to an entity that does not exist any more.

EnTT can call a function just before a component is removed. This happens for `remove()`, for `destroy()` and for `clear()`. So whoever destroys an entity, and in whichever way, its links are cleaned up first. The children become entities without a parent.

**A free function and not a member** is important here. `Scene` can be moved, and the registry moves with it. A connected member function would remember the address of the old `Scene`.

### Putting it below a parent

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
             m_Registry.emplace_or_replace<Disabled>(entity);
     }
 
+    bool Scene::SetParent(entt::entity child, entt::entity parent, bool keepWorld)
+    {
+        if (!m_Registry.valid(child) || !m_Registry.all_of<Transform>(child)) return false;
+        if (parent != entt::null)
+        {
+            if (!m_Registry.valid(parent) || !m_Registry.all_of<Transform>(parent)) return false;
+            if (parent == child || IsBelow(parent, child)) return false;  // This would be a circle
+        }
+        if (parent == GetParent(child)) return true;
+
+        const glm::mat4 world = ComputeWorldMatrix(child);
+
+        if (m_Registry.all_of<Hierarchy>(child))
+            Unlink(m_Registry, child);
+
+        glm::mat4 parentWorld(1.0f);
+        if (parent != entt::null)
+        {
+            parentWorld = ComputeWorldMatrix(parent);
+
+            // Append it to the children of the parent
+            auto& parentLinks = m_Registry.get_or_emplace<Hierarchy>(parent);
+            auto& childLinks = m_Registry.get_or_emplace<Hierarchy>(child);
+            childLinks.Parent = parent;
+            childLinks.Previous = parentLinks.LastChild;
+            if (parentLinks.LastChild != entt::null)
+                m_Registry.get<Hierarchy>(parentLinks.LastChild).Next = child;
+            else
+                parentLinks.FirstChild = child;
+            parentLinks.LastChild = child;
+        }
+
+        // world = parentWorld * local. A parent with a scale of 0 has no inverse
+        if (keepWorld && glm::determinant(parentWorld) != 0.0f)
+            m_Registry.get<Transform>(child) = Transform::FromMatrix(glm::inverse(parentWorld) * world);
+        return true;
+    }
+
     Camera Scene::GetCamera(entt::entity entity, float aspectRatio) const
     {
         // A minimized window has the size 0x0, which gives no usable ratio
```

**The first checks** refuse what makes no sense. The most important one is the circle: if the vase hangs on the flowers and the flowers hang on the vase, a walk upwards never ends.

**`ComputeWorldMatrix(child)`** must run before `Unlink()`. After it, the old parent is gone, and with it the place that we want to keep.

**`keepWorld`** decides which of two things stays the same. We look for the `Transform` that gives the old world matrix below the new parent:

$$
M_{local} = M_{parent\,world}^{-1} \cdot M_{world}
$$

In words: we take the place in the world and undo everything that the parent will do. This is what you want when you attach something by hand. Code that builds a scene often wants the opposite. "The lamp is 1.7 units away from its pivot" is a number relative to the parent, so there we pass `false`.

> [!WARNING]
> `get_or_emplace<Hierarchy>(child)` comes after the same call for the parent, although we already have a reference to `parentLinks`. This is safe: when a storage of EnTT grows, its components stay where they are. When a component is *removed*, the last one moves into the gap. Do not keep a reference across `destroy()` or `remove()`.

### Walking through the tree

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
 
     void Scene::Remove(entt::entity entity)
     {
-        if (m_Registry.valid(entity))
-            m_Registry.destroy(entity);
+        if (!m_Registry.valid(entity)) return;
+
+        for (entt::entity each : GetBranch(entity))
+            m_Registry.destroy(each);
     }
 
     void Scene::SetEnabled(entt::entity entity, bool enabled)
...
         return true;
     }
 
+    entt::entity Scene::GetParent(entt::entity entity) const
+    {
+        const auto* links = m_Registry.try_get<Hierarchy>(entity);
+        return links ? links->Parent : entt::null;
+    }
+
+    std::vector<entt::entity> Scene::GetChildren(entt::entity entity) const
+    {
+        std::vector<entt::entity> children;
+        if (const auto* links = m_Registry.try_get<Hierarchy>(entity))
+        {
+            for (entt::entity child = links->FirstChild; child != entt::null;
+                child = m_Registry.get<Hierarchy>(child).Next)
+            {
+                children.push_back(child);
+            }
+        }
+        return children;
+    }
+
+    bool Scene::IsBelow(entt::entity entity, entt::entity ancestor) const
+    {
+        for (entity = GetParent(entity); entity != entt::null; entity = GetParent(entity))
+        {
+            if (entity == ancestor) return true;
+        }
+        return false;
+    }
+
+    glm::mat4 Scene::ComputeWorldMatrix(entt::entity entity) const
+    {
+        glm::mat4 world(1.0f);
+        for (; entity != entt::null; entity = GetParent(entity))
+            world = m_Registry.get<Transform>(entity).GetModelMatrix() * world;
+        return world;
+    }
+
+    std::vector<entt::entity> Scene::GetBranch(entt::entity entity) const
+    {
+        std::vector<entt::entity> branch = { entity };
+        for (size_t i = 0; i < branch.size(); i++)  // Grows while we walk through it
+        {
+            const std::vector<entt::entity> children = GetChildren(branch[i]);
+            branch.insert(branch.end(), children.begin(), children.end());
+        }
+        return branch;
+    }
+
     Camera Scene::GetCamera(entt::entity entity, float aspectRatio) const
     {
         // A minimized window has the size 0x0, which gives no usable ratio
```

**`Remove()`** deletes the whole branch. It first collects all handles and then destroys them, so it does not walk along links that it is just cutting.

**`GetBranch()`** has no recursion. The vector is the list of entities that we still have to visit, and at the same time the result. The loop asks for `size()` again in each round, because it grows on the way. We use an index and not an iterator, because an iterator is no longer valid after `insert()`.

Build and run. The picture is the same, because no entity has a parent yet.

---

## Step 2: The World Transform System

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Components.h
 // Chapter 52: Core Components — the parts that SceneObject was made of, and the lens of a camera.
-// Chapter 53: Systems Architecture — Hierarchy.
+// Chapter 53: Systems Architecture — Hierarchy, and the results of the world transform system.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.
 
 #pragma once
 
 #include "VizEngine/Core/Material.h"
 #include "VizEngine/Core/Mesh.h"
+#include "VizEngine/Core/Transform.h"
 #include "VizEngine/OpenGL/VertexBuffer.h"
 #include <entt/entity/entity.hpp>
 #include <memory>
...
 	};
 
 	// Without data: it only matters whether an entity has it.
-	// The renderer leaves out meshes and lights that are disabled
+	// The renderer leaves out meshes and lights that are disabled, and everything below them
 	struct Disabled {};
 
 	// Connects an entity with its parent and its children (Chapter 53).
...
 		entt::entity Previous = entt::null;  // The children of one parent form a list
 		entt::entity Next = entt::null;
 	};
+
+	// Scene::UpdateWorldTransforms() writes the next two. Everybody else only reads them (Chapter 53)
+
+	// Where the entity is in the world. Transform says where it is relative to its parent
+	struct WorldTransform
+	{
+		glm::mat4 Matrix = glm::mat4(1.0f);
+
+		// What Matrix was computed from. If it is still the same, there is nothing to do
+		Transform Local;
+		entt::entity Parent = entt::null;
+
+		glm::vec3 GetPosition() const { return glm::vec3(Matrix[3]); }
+	};
+
+	// The entity or one of its ancestors is Disabled. This is what the renderer asks for
+	struct Inactive {};
 }
```

Both new components are **results**. You never set them. If you move an object, you change its `Transform`, and the system does the rest.

**`Inactive`** answers a problem with `Disabled`. If you switch off the vase, the flowers must disappear too. We could give them `Disabled` as well. But then, when you switch the vase on again, nobody knows whether the flowers were already off before. So `Disabled` stays what the user wants for this one entity, and `Inactive` is what follows from it for the branch.

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Scene.h
 // Chapter 51: ECS with EnTT — an entt::registry replaces the vector, handles replace indices.
 // Chapter 52: Core Components — entities are built from small components. The scene has cameras.
-// Chapter 53: Systems Architecture — parents and children.
+// Chapter 53: Systems Architecture — parents and children, and the system for world transforms.
 
 #pragma once
 
...
         // Without one of them it is a default camera. A camera has no roll and no scale
         Camera GetCamera(entt::entity entity, float aspectRatio) const;
 
+        // Compute WorldTransform and Inactive for all entities (Chapter 53). Call it once per frame,
+        // after everything that changes a Transform and before everything that draws
+        void UpdateWorldTransforms();
+
     private:
-        // Where the entity is in the world, calculated from all its parents
+        // The world matrix as it is now, without waiting for UpdateWorldTransforms()
         glm::mat4 ComputeWorldMatrix(entt::entity entity) const;
 
         // The entity and everything below it. Parents come before their children
```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
         return false;
     }
 
+    void Scene::UpdateWorldTransforms()
+    {
+        // Inactive: every entity that is disabled, and everything below it
+        m_Registry.clear<Inactive>();
+        for (entt::entity disabled : m_Registry.view<Disabled>())
+        {
+            if (m_Registry.all_of<Inactive>(disabled)) continue;  // Below one that is already done
+            for (entt::entity entity : GetBranch(disabled))
+                m_Registry.emplace_or_replace<Inactive>(entity);
+        }
+
+        // Start with the entities that have no parent, and go down from each. A child needs the
+        // matrix of its parent, so the parent is always first
+        struct Visit { entt::entity Entity; bool ParentChanged; };
+        std::vector<Visit> open;
+        for (entt::entity root : m_Registry.view<Transform>())
+        {
+            if (GetParent(root) != entt::null) continue;
+
+            open.push_back({ root, false });
+            while (!open.empty())
+            {
+                const auto [entity, parentChanged] = open.back();
+                open.pop_back();
+
+                const auto& local = m_Registry.get<Transform>(entity);
+                const auto* links = m_Registry.try_get<Hierarchy>(entity);
+                const entt::entity parent = links ? links->Parent : entt::null;
+
+                const bool isNew = !m_Registry.all_of<WorldTransform>(entity);
+                auto& world = m_Registry.get_or_emplace<WorldTransform>(entity);
+
+                // Most objects do not move. Comparing is much cheaper than computing the matrix
+                const bool changed = isNew || parentChanged || world.Parent != parent || world.Local != local;
+                if (changed)
+                {
+                    world.Local = local;
+                    world.Parent = parent;
+                    world.Matrix = local.GetModelMatrix();
+                    if (parent != entt::null)
+                        world.Matrix = m_Registry.get<WorldTransform>(parent).Matrix * world.Matrix;
+                }
+
+                if (!links) continue;
+                for (entt::entity child = links->FirstChild; child != entt::null;
+                    child = m_Registry.get<Hierarchy>(child).Next)
+                {
+                    open.push_back({ child, changed });
+                }
+            }
+        }
+    }
+
     glm::mat4 Scene::ComputeWorldMatrix(entt::entity entity) const
     {
         glm::mat4 world(1.0f);
```

**`Inactive`** is removed from all entities and then set again. This is simpler than finding out what has changed, and it costs nothing when nothing is disabled. It is a loop of its own, because the sun and the instanced cubes can be disabled too, and they have no `Transform`.

**The walk** starts at each entity without a parent and goes down. `open` holds the entities that we still have to visit. An entity puts its children there only after its own matrix is ready, so the parent is always first. We do not use a recursive function, because a very long chain of entities would then need a very large stack.

**`changed`** saves work. Most objects of a scene stand still. For them we compare nine numbers and are done. The matrix must be calculated again in four cases:

| Condition | Example |
|---|---|
| `isNew` | The entity was just created |
| `parentChanged` | The vase moved, so the flowers did too, although their own numbers are the same |
| `world.Parent != parent` | Attached somewhere else, with the same numbers |
| `world.Local != local` | `Spin`, `Hover`, the panel |

We could also ask everybody who changes a `Transform` to set a flag. But the panel writes directly into the fields, and so do the systems. Sooner or later somebody forgets the flag, and an object stays behind. A comparison cannot be forgotten.

**Disabled branches** are calculated like all others. Then everything is at the right place when you switch it on again. The camera also needs this, because it can hang below an object that is switched off.

One more case is missing. If somebody removes the `Transform` of an entity, its `WorldTransform` would stay, and the renderer would continue to draw the object:

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
             Unlink(registry, registry.get<Hierarchy>(entity).FirstChild);
     }
 
+    // Without a Transform, an entity has no place in the world and no place in a hierarchy
+    static void OnTransformDestroyed(entt::registry& registry, entt::entity entity)
+    {
+        registry.remove<WorldTransform, Hierarchy>(entity);
+    }
+
     Scene::Scene()
     {
-        // A free function, not a member: a member would still point to the old scene after a move
+        // Free functions, not members: a member would still point to the old scene after a move
         m_Registry.on_destroy<Hierarchy>().connect<&OnHierarchyDestroyed>();
+        m_Registry.on_destroy<Transform>().connect<&OnTransformDestroyed>();
     }
 
     entt::entity Scene::Create(const std::string& name)
```

This removes `Hierarchy` too, which calls the first function. So the children are free as well.

Build it. Nobody calls the system yet.

---

## Step 3: Reading the Result

Every pass has a view of `Transform` and calculates the model matrix from it. Now the matrix is there already. The change is the same everywhere: `WorldTransform` for `Transform`, and `Inactive` for `Disabled`.

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.cpp`:**

```diff
 		m_ShadowDepthShader->SetMatrix4fv("u_LightSpaceMatrix", lightSpaceMatrix);
 
 		// Regular objects: one u_Model per draw
-		for (auto [entity, transform, object] :
-			scene.GetRegistry().view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
+		for (auto [entity, world, object] :
+			scene.GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
 			if (!object.MeshPtr) continue;
 
-			glm::mat4 model = transform.GetModelMatrix();
+			const glm::mat4& model = world.Matrix;
 			m_ShadowDepthShader->SetMatrix4fv("u_Model", model);
 
 			// Depth is all or nothing, so a blended surface casts a shadow from half opacity on (Chapter 42c)
...
 			m_InstancedShadowDepthShader->SetMatrix4fv("u_LightSpaceMatrix", lightSpaceMatrix);
 
 			for (auto [entity, object, instances] :
-				scene.GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Disabled>).each())
+				scene.GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Inactive>).each())
 			{
 				if (!object.MeshPtr) continue;
 
```

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.cpp`:**

```diff
 		m_Shader->SetMatrix4fv("u_Projection", projection);
 
 		// Transparent objects are left out: they would hide the opaque objects behind them
-		for (auto [entity, transform, object] :
-			scene.GetRegistry().view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
+		for (auto [entity, world, object] :
+			scene.GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
 			if (!object.MeshPtr || object.Surface.IsTransparent()) continue;
 
-			const glm::mat4 model = transform.GetModelMatrix();
+			const glm::mat4& model = world.Matrix;
 			m_Shader->SetMatrix4fv("u_Model", model);
 			m_Shader->SetMatrix3fv("u_NormalMatrix", glm::transpose(glm::inverse(glm::mat3(model))));
 
...
 			m_InstancedShader->SetMatrix4fv("u_Projection", projection);
 
 			for (auto [entity, object, instances] :
-				scene.GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Disabled>).each())
+				scene.GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Inactive>).each())
 			{
 				if (!object.MeshPtr) continue;
 
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff
 				texture->Bind(slot);
 		};
 
-		for (auto [entity, transform, object] :
-			scene.GetRegistry().view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
+		for (auto [entity, world, object] :
+			scene.GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
 			const Material& material = object.Surface;
 			if (!object.MeshPtr || material.IsTransparent()) continue;
...
 			bindMap("u_UseAOTexture", material.OcclusionTexture, TextureSlots::AO);
 			bindMap("u_UseEmissiveTexture", material.EmissiveTexture, TextureSlots::Emissive);
 
-			const glm::mat4 model = transform.GetModelMatrix();
+			const glm::mat4& model = world.Matrix;
 			shader.SetMatrix4fv("u_Model", model);
 			shader.SetMatrix3fv("u_NormalMatrix", glm::transpose(glm::inverse(glm::mat3(model))));
 
...
 		m_GeometryInstancedShader->SetMatrix4fv("u_Projection", projection);
 
 		for (auto [entity, object, instances] :
-			scene.GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Disabled>).each())
+			scene.GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Inactive>).each())
 		{
 			if (!object.MeshPtr) continue;
 
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.h`:**

```diff
 // Chapter 48: Runs SSAO and passes the result to the lighting shaders.
 // Chapter 49: The same for SSR.
 // Chapter 52: Draws a Transform and a MeshRenderer instead of a SceneObject.
+// Chapter 53: Draws with the matrix of a WorldTransform.
 
 #pragma once
 
...
 
 namespace VizEngine
 {
-	struct Transform;
 	struct MeshRenderer;
 
 	/**
...
 		/**
 		 * Render a single object with PBR material.
 		 */
-		void RenderSingleObject(const Transform& transform, const MeshRenderer& object, const RenderPassData& data);
+		void RenderSingleObject(const glm::mat4& model, const MeshRenderer& object, const RenderPassData& data);
 
 		/**
 		 * Render an instanced object with the instanced shader.
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff
 	void ForwardRenderPath::RenderOpaqueObjects(const RenderPassData& data)
 	{
 		// Opaque objects first (transparent ones wait for ExecuteTransparent)
-		for (auto [entity, transform, object] :
-			data.ScenePtr->GetRegistry().view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
+		for (auto [entity, world, object] :
+			data.ScenePtr->GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
 			if (object.MeshPtr && !object.Surface.IsTransparent())
-				RenderSingleObject(transform, object, data);
+				RenderSingleObject(world.Matrix, object, data);
 		}
 		data.RendererPtr->DisableFaceCulling();  // RenderSingleObject() may leave it on (Chapter 42c)
 
...
 	void ForwardRenderPath::RenderInstancedObjects(const RenderPassData& data)
 	{
 		for (auto [entity, object, instances] :
-			data.ScenePtr->GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Disabled>).each())
+			data.ScenePtr->GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Inactive>).each())
 		{
 			if (object.MeshPtr)
 				RenderInstancedObject(object, instances.Count, data);
...
 
 		auto& registry = data.ScenePtr->GetRegistry();
 		std::vector<entt::entity> transparentObjects;
-		for (auto [entity, transform, object] :
-			registry.view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
+		for (auto [entity, world, object] :
+			registry.view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
 			if (object.MeshPtr && object.Surface.IsTransparent())
 				transparentObjects.push_back(entity);
...
 			glm::vec3 camPos = data.CameraPtr->GetPosition();
 			std::sort(transparentObjects.begin(), transparentObjects.end(),
 				[&](entt::entity a, entt::entity b) {
-					float distA = glm::length(registry.get<Transform>(a).Position - camPos);
-					float distB = glm::length(registry.get<Transform>(b).Position - camPos);
+					float distA = glm::length(registry.get<WorldTransform>(a).GetPosition() - camPos);
+					float distB = glm::length(registry.get<WorldTransform>(b).GetPosition() - camPos);
 					return distA > distB;
 				});
 
...
 
 			for (entt::entity entity : transparentObjects)
 			{
-				RenderSingleObject(registry.get<Transform>(entity), registry.get<MeshRenderer>(entity), data);
+				RenderSingleObject(registry.get<WorldTransform>(entity).Matrix, registry.get<MeshRenderer>(entity), data);
 			}
 
 			renderer.DisableFaceCulling();
...
 		}
 	}
 
-	void ForwardRenderPath::RenderSingleObject(const Transform& transform, const MeshRenderer& object,
+	void ForwardRenderPath::RenderSingleObject(const glm::mat4& model, const MeshRenderer& object,
 		const RenderPassData& data)
 	{
 		const Material& surface = object.Surface;
...
 		material.Bind();
 
 		// Set per-object matrices directly on shader (after Bind ensures shader is active)
-		glm::mat4 model = transform.GetModelMatrix();
 		glm::mat3 normalMatrix = glm::transpose(glm::inverse(glm::mat3(model)));
 		shader->SetMatrix4fv("u_Model", model);
 		shader->SetMatrix3fv("u_NormalMatrix", normalMatrix);
```

The sorting of transparent objects needs the world position too. The position in the `Transform` of the glass is near zero, because it is relative to the vase. With it, the vase would be sorted as if it stood in the middle of the scene.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		// Lights and cameras have no mesh to outline (Chapter 52).
 		// Instanced objects get no outline: both passes place the mesh with u_Model, but an instanced
 		// object's transforms live in its instance buffer, so we would outline a mesh that is not there
-		if (!registry.all_of<Transform, MeshRenderer>(m_SelectedObject)) return;
-		if (registry.any_of<Instances, Disabled>(m_SelectedObject)) return;
+		if (!registry.all_of<WorldTransform, MeshRenderer>(m_SelectedObject)) return;
+		if (registry.any_of<Instances, Inactive>(m_SelectedObject)) return;
 
-		const glm::mat4 model = registry.get<Transform>(m_SelectedObject).GetModelMatrix();
+		const glm::mat4 model = registry.get<WorldTransform>(m_SelectedObject).Matrix;
 		const auto& mesh = registry.get<MeshRenderer>(m_SelectedObject).MeshPtr;
 		const Material& surface = registry.get<MeshRenderer>(m_SelectedObject).Surface;
 		if (!mesh) return;
```

**Update `VizEngine/src/VizEngine/Renderer/LightManager.cpp`:**

```diff
         const auto& registry = scene.GetRegistry();
 
         ClearDirectionalLight();
-        for (auto [entity, light] : registry.view<const DirectionalLight>(entt::exclude<Disabled>).each())
+        for (auto [entity, light] : registry.view<const DirectionalLight>(entt::exclude<Inactive>).each())
         {
             SetDirectionalLight(light);
             break;
         }
 
         ClearPointLights();
-        for (auto [entity, transform, light] :
-            registry.view<const Transform, const PointLight>(entt::exclude<Disabled>).each())
+        for (auto [entity, world, light] :
+            registry.view<const WorldTransform, const PointLight>(entt::exclude<Inactive>).each())
         {
-            AddPointLight(transform.Position, light);
+            AddPointLight(world.GetPosition(), light);
         }
     }
 
```

A light is now where its parent takes it. Its range does not change with the scale of the parent, because `Range` is a number of the light and not of the `Transform`.

Without the system, no entity has a `WorldTransform`, and the views are empty. So the Sandbox must call it:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
 		UpdateSpin(deltaTime * m_AnimationSpeed);
 		UpdateHover(deltaTime * m_AnimationSpeed);
+		m_Scene.UpdateWorldTransforms();  // Last: it reads what all others have changed (Chapter 53)
 
 		// =========================================================================
 		// Sync settings to SceneRenderer (in case ImGui changed them)
```

Build and run. The picture is the same as before. Then remove this one line for a moment. All objects are gone. But the instanced cubes, which are switched off, now hang in the sky: they have no `Transform`, so they do not wait for a matrix, and nobody has marked them as `Inactive`. Put the line back.

---

## Step 4: A Camera That Follows

`Scene::GetCamera()` still reads the angles of the `Transform`. Below a turned parent they are wrong, and there is no simple way to repair them: if you add the angles of the parent to those of the child, you do not get the rotation that the matrices describe.

Our `Camera` stores pitch and yaw, and two angles cannot even describe a camera that is tilted to the side. So it now stores its three axes. The angles are calculated from them when somebody asks.

**Update `VizEngine/src/VizEngine/Core/Camera.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Camera.h
+// Chapter 53: Systems Architecture — keeps its axes instead of angles, so it can follow a parent.
 
 #pragma once
 
 #include "VizEngine/Core.h"
 #include "glm.hpp"
 #include "gtc/matrix_transform.hpp"
+#include <cmath>
 
 namespace VizEngine
 {
...
         void SetFOV(float fov);                    // In DEGREES
         void SetAspectRatio(float aspectRatio);
 
+        // Take position and direction from the world matrix of an entity (Chapter 53).
+        // The camera looks along the +Z axis of the entity. Its scale has no effect
+        void SetWorldMatrix(const glm::mat4& world);
+
         // Getters
         const glm::vec3& GetPosition() const { return m_Position; }
-        float GetPitch() const { return m_Pitch; }  // Returns RADIANS
-        float GetYaw() const { return m_Yaw; }      // Returns RADIANS
+        // Both return RADIANS
+        float GetPitch() const { return std::asin(glm::clamp(m_Forward.y, -1.0f, 1.0f)); }
+        float GetYaw() const { return std::atan2(m_Forward.x, m_Forward.z); }
         float GetFOV() const { return m_FOV; }      // Returns DEGREES
 
         // Matrix getters
...
         void MoveUp(float amount);
 
         // Direction vectors
-        glm::vec3 GetForward() const;
-        glm::vec3 GetRight() const;
-        glm::vec3 GetUp() const;
+        const glm::vec3& GetForward() const { return m_Forward; }
+        const glm::vec3& GetRight() const { return m_Right; }
+        const glm::vec3& GetUp() const { return m_Up; }
 
     private:
         void RecalculateViewMatrix();
         void RecalculateProjectionMatrix();
 
         glm::vec3 m_Position;
-        float m_Pitch;  // Up/down rotation (RADIANS)
-        float m_Yaw;    // Left/right rotation (RADIANS)
+        glm::vec3 m_Forward;
+        glm::vec3 m_Right;
+        glm::vec3 m_Up;
 
         float m_FOV;    // Field of view (DEGREES)
         float m_AspectRatio;
```

**Update `VizEngine/src/VizEngine/Core/Camera.cpp`:**

```diff
 {
     Camera::Camera(float fov, float aspectRatio, float nearPlane, float farPlane)
         : m_Position(0.0f, 0.0f, 0.0f)
-        , m_Pitch(0.0f)
-        , m_Yaw(0.0f)
         , m_FOV(fov)
         , m_AspectRatio(aspectRatio)
         , m_NearPlane(nearPlane)
         , m_FarPlane(farPlane)
     {
-        RecalculateViewMatrix();
+        SetRotation(0.0f, 0.0f);
         RecalculateProjectionMatrix();
     }
...
 
     void Camera::SetRotation(float pitch, float yaw)
     {
-        m_Pitch = pitch;
-        m_Yaw = yaw;
+        m_Forward = glm::normalize(glm::vec3(
+            cos(pitch) * sin(yaw),
+            sin(pitch),
+            cos(pitch) * cos(yaw)
+        ));
+        m_Right = glm::normalize(glm::cross(m_Forward, glm::vec3(0.0f, 1.0f, 0.0f)));
+        m_Up = glm::normalize(glm::cross(m_Right, m_Forward));
+        RecalculateViewMatrix();
+    }
+
+    void Camera::SetWorldMatrix(const glm::mat4& world)
+    {
+        m_Position = glm::vec3(world[3]);
+
+        // A scale of 0 leaves no axes. Then the camera keeps its old ones
+        if (glm::determinant(glm::mat3(world)) != 0.0f)
+        {
+            // The passes expect axes of length 1 at right angles, whatever the scale of a parent does
+            m_Forward = glm::normalize(glm::vec3(world[2]));
+            m_Right = glm::normalize(glm::cross(m_Forward, glm::vec3(world[1])));
+            m_Up = glm::cross(m_Right, m_Forward);
+        }
         RecalculateViewMatrix();
     }
 
...
         RecalculateProjectionMatrix();
     }
 
-    glm::vec3 Camera::GetForward() const
-    {
-        return glm::vec3(
-            cos(m_Pitch) * sin(m_Yaw),
-            sin(m_Pitch),
-            cos(m_Pitch) * cos(m_Yaw)
-        );
-    }
-
-    glm::vec3 Camera::GetRight() const
-    {
-        return glm::normalize(glm::cross(GetForward(), glm::vec3(0, 1, 0)));
-    }
-
-    glm::vec3 Camera::GetUp() const
-    {
-        return glm::normalize(glm::cross(GetRight(), GetForward()));
-    }
-
     void Camera::Move(const glm::vec3& offset)
     {
         m_Position += offset;
...
 
     void Camera::MoveForward(float amount)
     {
-        m_Position += GetForward() * amount;
+        m_Position += m_Forward * amount;
         RecalculateViewMatrix();
     }
 
     void Camera::MoveRight(float amount)
     {
-        m_Position += GetRight() * amount;
+        m_Position += m_Right * amount;
         RecalculateViewMatrix();
     }
 
     void Camera::MoveUp(float amount)
     {
-        m_Position += GetUp() * amount;
+        m_Position += m_Up * amount;
         RecalculateViewMatrix();
     }
 
     void Camera::RecalculateViewMatrix()
     {
-        m_ViewMatrix = glm::lookAt(m_Position, m_Position + GetForward(), glm::vec3(0, 1, 0));
+        m_ViewMatrix = glm::lookAt(m_Position, m_Position + m_Forward, m_Up);
     }
 
     void Camera::RecalculateProjectionMatrix()
```

**`SetRotation()`** does what the three getters did before. All functions from **Chapter 14** work as they did.

**`SetWorldMatrix()`** takes z as the forward direction and y as a first guess for up. The right side is at a right angle to both, and the real up direction at a right angle to the other two. Why not just take all three columns? Because the parent may have a scale. Below our vase, which is 16 times as large as its file says, the axes would have a length of 16. The normals in view space, the ambient occlusion and the reflections all expect a view matrix that only turns and moves.

**Two cross products** also give the correct side. The right side of our camera is the -X axis of its `Transform`, as we saw in **Chapter 52**.

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
         const entt::registry& GetRegistry() const { return m_Registry; }
 
         // The camera that a Transform and a CameraLens describe, for this frame (Chapter 52).
-        // Without one of them it is a default camera. A camera has no roll and no scale
+        // It follows the parents of the entity (Chapter 53), so call UpdateWorldTransforms() before.
+        // Without a WorldTransform or a CameraLens it is a default camera
         Camera GetCamera(entt::entity entity, float aspectRatio) const;
 
         // Compute WorldTransform and Inactive for all entities (Chapter 53). Call it once per frame,
```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
         if (!std::isfinite(aspectRatio) || aspectRatio <= 0.0f)
             aspectRatio = 1.0f;
 
-        if (!m_Registry.valid(entity) || !m_Registry.all_of<Transform, CameraLens>(entity))
+        if (!m_Registry.valid(entity) || !m_Registry.all_of<WorldTransform, CameraLens>(entity))
             return Camera(45.0f, aspectRatio);
 
-        const auto& transform = m_Registry.get<Transform>(entity);
         const auto& lens = m_Registry.get<CameraLens>(entity);
 
         Camera camera(lens.FOV, aspectRatio, lens.NearPlane, lens.FarPlane);
-        camera.SetPosition(transform.Position);
-
-        // A positive pitch looks up, a positive rotation around x turns +Z down.
-        // Straight up or down the camera would not know where its right side is
-        camera.SetRotation(glm::clamp(-transform.Rotation.x, -1.5f, 1.5f), transform.Rotation.y);
+        camera.SetWorldMatrix(m_Registry.get<WorldTransform>(entity).Matrix);
         return camera;
     }
 
```

The limit of 1.5 and the minus are gone. There is no angle left that could be wrong, and a camera can look straight up.

### The systems in order

The camera controls built a `Camera`, moved it and wrote it back. This does not work any more. `GetCamera()` returns the place in the world, but the `Transform` needs the place relative to the parent. The controls become a system that changes the `Transform` directly:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		}
 
 		// =========================================================================
-		// Camera Controller
+		// Systems (Chapters 51, 53)
 		// =========================================================================
-		// Move a camera of this frame, then write it back to its components (Chapter 52)
-		auto& registry = m_Scene.GetRegistry();
-		VizEngine::Camera camera = m_Scene.GetCamera(m_CameraEntity, GetAspectRatio());
-
-		// Input is polled, so ask whether ImGui uses it (Chapter 26)
-		auto& uiManager = VizEngine::Engine::Get().GetUIManager();
-
-		float speed = m_MoveSpeed * deltaTime;
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::LeftShift))
-			speed *= m_SprintMultiplier;
-		if (uiManager.WantsKeyboard())
-			speed = 0.0f;  // The keys belong to a panel
-
-		// WASD movement
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::W)) camera.MoveForward(speed);
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::S)) camera.MoveForward(-speed);
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::A)) camera.MoveRight(-speed);
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::D)) camera.MoveRight(speed);
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::E)) camera.MoveUp(speed);
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::Q)) camera.MoveUp(-speed);
-
-		// Mouse look (hold right mouse button)
-		if (!uiManager.WantsMouse() && VizEngine::Input::IsMouseButtonHeld(VizEngine::MouseCode::Right))
-		{
-			glm::vec2 delta = VizEngine::Input::GetMouseDelta();
-			float yaw = camera.GetYaw() - delta.x * m_LookSensitivity;
-			float pitch = camera.GetPitch() - delta.y * m_LookSensitivity;
-			pitch = glm::clamp(pitch, -1.5f, 1.5f);
-			camera.SetRotation(pitch, yaw);
-		}
-
-		// Scroll zoom
-		float scroll = uiManager.WantsMouse() ? 0.0f : VizEngine::Input::GetScrollDelta();
-		if (scroll != 0.0f)
-		{
-			float fov = camera.GetFOV() - scroll * 2.0f;
-			camera.SetFOV(glm::clamp(fov, 10.0f, 90.0f));
-		}
-
-		if (registry.valid(m_CameraEntity))
-		{
-			auto& transform = registry.get<VizEngine::Transform>(m_CameraEntity);
-			transform.Position = camera.GetPosition();
-			transform.Rotation.x = -camera.GetPitch();  // Same sign as in Scene::GetCamera()
-			transform.Rotation.y = camera.GetYaw();
-			registry.get<VizEngine::CameraLens>(m_CameraEntity).FOV = camera.GetFOV();
-		}
-
-		// =========================================================================
-		// Systems (Chapter 51)
-		// =========================================================================
-		UpdateSpin(deltaTime * m_AnimationSpeed);
+		// The order matters: who changes a Transform comes before who reads the result
+		UpdateCamera(deltaTime);                       // Input
+		UpdateSpin(deltaTime * m_AnimationSpeed);      // Animation
 		UpdateHover(deltaTime * m_AnimationSpeed);
-		m_Scene.UpdateWorldTransforms();  // Last: it reads what all others have changed (Chapter 53)
+		m_Scene.UpdateWorldTransforms();               // Results, for the camera, the lights and all passes
 
 		// =========================================================================
 		// Sync settings to SceneRenderer (in case ImGui changed them)
...
 	// =========================================================================
 	// Systems (Chapter 51)
 	// =========================================================================
-	// Each one visits the entities that have all the components in its view, in no special order.
+	// Moves the camera with keys and mouse (Chapter 53)
+	void UpdateCamera(float deltaTime)
+	{
+		auto& registry = m_Scene.GetRegistry();
+		if (!registry.valid(m_CameraEntity)) return;
+
+		auto& transform = registry.get<VizEngine::Transform>(m_CameraEntity);
+		auto& lens = registry.get<VizEngine::CameraLens>(m_CameraEntity);
+
+		// Input is polled, so ask whether ImGui uses it (Chapter 26)
+		auto& uiManager = VizEngine::Engine::Get().GetUIManager();
+
+		float speed = m_MoveSpeed * deltaTime;
+		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::LeftShift))
+			speed *= m_SprintMultiplier;
+		if (uiManager.WantsKeyboard())
+			speed = 0.0f;  // The keys belong to a panel
+
+		// The camera looks along its Z axis, and its right side is -X (Chapter 53).
+		// Relative to the parent, like everything in a Transform
+		const glm::mat4 local = VizEngine::Transform(glm::vec3(0.0f), transform.Rotation).GetModelMatrix();
+		const glm::vec3 forward(local[2]);
+		const glm::vec3 right(-local[0]);
+		const glm::vec3 up(local[1]);
+
+		// WASD movement
+		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::W)) transform.Position += forward * speed;
+		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::S)) transform.Position -= forward * speed;
+		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::A)) transform.Position -= right * speed;
+		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::D)) transform.Position += right * speed;
+		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::E)) transform.Position += up * speed;
+		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::Q)) transform.Position -= up * speed;
+
+		// Mouse look (hold right mouse button)
+		if (!uiManager.WantsMouse() && VizEngine::Input::IsMouseButtonHeld(VizEngine::MouseCode::Right))
+		{
+			glm::vec2 delta = VizEngine::Input::GetMouseDelta();
+			transform.Rotation.y -= delta.x * m_LookSensitivity;
+			transform.Rotation.x += delta.y * m_LookSensitivity;  // Positive turns the camera down
+			transform.Rotation.x = glm::clamp(transform.Rotation.x, -1.5f, 1.5f);
+		}
+
+		// Scroll zoom
+		float scroll = uiManager.WantsMouse() ? 0.0f : VizEngine::Input::GetScrollDelta();
+		if (scroll != 0.0f)
+			lens.FOV = glm::clamp(lens.FOV - scroll * 2.0f, 10.0f, 90.0f);
+	}
+
+	// The others visit the entities that have all the components in their view, in no special order.
 	// They only ask for a Transform, so they also move lights and cameras (Chapter 52)
 	void UpdateSpin(float deltaTime)
 	{
```

The systems are now four calls in a row, and they stand in the order of the diagram.

**`local`** is the rotation of the camera without position and scale. Its columns are the three directions in which the keys move. They are relative to the parent, like the position to which we add them.

**The mouse** adds `delta.y` where it was subtracted before. A positive `Rotation.x` looks down, a positive pitch looked up.

Build and run. Fly around. It feels the same as before.

---

## Step 5: The Tree in the Sandbox

### The list

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		uiManager.Text("Entities (%zu)", objects.size());
 		uiManager.Separator();
 
-		// A view starts with the newest entity, so go backwards to see the oldest first
+		// A view starts with the newest entity, so go backwards to see the oldest first.
+		// Children follow their parent (Chapter 53)
 		for (auto it = objects.rbegin(); it != objects.rend(); ++it)
 		{
-			const entt::entity entity = *it;
-			if (uiManager.Selectable(objects.get<VizEngine::Name>(entity).Value.c_str(), entity == m_SelectedObject))
-			{
-				m_SelectedObject = entity;
-			}
+			if (m_Scene.GetParent(*it) == entt::null)
+				DrawBranch(uiManager, *it, 0);
 		}
 
 		uiManager.Separator();
...
 		uiManager.SliderFloat("Outline Scale", &m_OutlineScale, 1.01f, 1.3f);
 	}
 
+	// One line for the entity, and one for everything below it (Chapter 53)
+	void DrawBranch(VizEngine::UIManager& uiManager, entt::entity entity, int depth)
+	{
+		const auto* name = m_Scene.GetRegistry().try_get<VizEngine::Name>(entity);
+		const std::string label = std::string(depth * 4, ' ') + (name ? name->Value : "(no name)");
+		if (uiManager.Selectable(label.c_str(), entity == m_SelectedObject))
+			m_SelectedObject = entity;
+
+		for (entt::entity child : m_Scene.GetChildren(entity))
+			DrawBranch(uiManager, child, depth + 1);
+	}
+
 	// One part for each component that the entity has (Chapter 52)
 	void DrawSelectedObject(VizEngine::UIManager& uiManager, entt::entity entity)
 	{
```

The loop starts only with entities that have no parent. `DrawBranch()` draws the others, each with four more spaces than its parent. It is recursive, because here the depth is small, and it is the shortest way to write it.

### Choosing a parent

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			DrawBranch(uiManager, child, depth + 1);
 	}
 
+	// Choose the parent of an entity (Chapter 53)
+	void DrawParent(VizEngine::UIManager& uiManager, entt::entity entity)
+	{
+		std::vector<entt::entity> parents = { entt::null };
+		std::vector<const char*> names = { "None" };
+		int current = 0;
+
+		// Everything with a place in the world, but not the entity itself and nothing below it
+		auto candidates = m_Scene.GetRegistry().view<VizEngine::Name, VizEngine::Transform>();
+		for (auto [candidate, name, transform] : candidates.each())
+		{
+			if (candidate == entity || m_Scene.IsBelow(candidate, entity)) continue;
+			if (candidate == m_Scene.GetParent(entity))
+				current = static_cast<int>(parents.size());
+			parents.push_back(candidate);
+			names.push_back(name.Value.c_str());
+		}
+
+		if (uiManager.Combo("Parent", &current, names.data(), static_cast<int>(names.size())))
+			m_Scene.SetParent(entity, parents[current]);
+	}
+
 	// One part for each component that the entity has (Chapter 52)
 	void DrawSelectedObject(VizEngine::UIManager& uiManager, entt::entity entity)
 	{
...
 		if (auto* transform = registry.try_get<VizEngine::Transform>(entity))
 		{
 			uiManager.Separator();
-			uiManager.Text("Transform");
+			uiManager.Text("Transform, relative to the parent");
+			DrawParent(uiManager, entity);
 			uiManager.DragFloat3("Position", &transform->Position.x, 0.1f);
 
 			glm::vec3 rotDegrees = transform->GetRotationDegrees();
...
 		uiManager.Separator();
 		if (uiManager.Button("Delete Object"))
 		{
+			// Everything below the entity goes too, but we always need the camera (Chapter 53)
+			if (m_Scene.IsBelow(m_CameraEntity, entity))
+				m_Scene.SetParent(m_CameraEntity, entt::null);
 			m_Scene.Remove(entity);
 			m_SelectedObject = entt::null;
 		}
```

**`DrawParent()`** builds two lists of the same length, one with handles for us and one with names for ImGui. The first entry is **None**. Entities below the selected one are left out, because `SetParent()` would refuse them.

**The camera** is the exception when you delete something. If it hangs on the object that you delete, it would go with it. We detach it first, and `SetParent()` keeps its place, so the picture does not jump.

### The circling lamp

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 
 		const entt::entity lamp = m_Scene.Add(m_SphereMesh, "Lamp");
 		auto& transform = registry.get<VizEngine::Transform>(lamp);
-		transform.Position = glm::vec3(0.0f, -0.6f, -6.0f);
+		transform.Position = glm::vec3(0.0f, 0.0f, -1.7f);  // Relative to the pivot
 		transform.Scale = glm::vec3(0.2f);
 
 		// The light sits inside the sphere, where it cannot light the surface. Emission does that,
...
 		light.Range = 8.0f;
 
 		registry.emplace<Hover>(lamp).Height = 1.5f;
+
+		// Nobody sees the pivot. It turns inside the sphere, and carries the lamp around it (Chapter 53)
+		const entt::entity pivot = m_Scene.Create("Lamp Pivot");
+		registry.emplace<VizEngine::Transform>(pivot).Position = glm::vec3(-1.5f, -0.6f, -4.0f);
+		registry.emplace<Spin>(pivot).Speed = 0.8f;
+		m_Scene.SetParent(lamp, pivot, false);
 	}
 
 	// Create a grid of instanced cubes
```

The pivot is an entity with a `Transform` and `Spin`, and nothing else. You cannot see it. It turns, and because the lamp is 1.7 units away from it, the lamp moves in a circle.

We have written no code for a circle. `Spin` turns the pivot, `Hover` moves the lamp up and down, and the world transform system puts both together. The light goes along too, because `LightManager` reads the same matrix as the passes.

Build and run. The lamp circles the gold sphere. When it passes behind it, its light falls on the duck, the cube and the pyramid.

---

## Step 6: The Nodes of a glTF File

The vase is still in two parts. We could attach the flowers to it with one more call. But look at the numbers in `CreateVase()`: they are copied from the file by hand.

A glTF file has **nodes** for this. A node has a name, a transformation, a list of children, and it can point to a mesh. This is the same tree that our scene has now. These are the nodes of the vase:

| Node | Mesh | Translation | Rotation |
|---|---|---|---|
| Flowers1 | Flowers | (0.0016, 0.0380, -0.0022) | |
| GlassAlpha | GlassAlpha | | 90 degrees around x |
| Flowers2 | Flowers | (0.1216, 0.0380, -0.0022) | |
| GlassTransmission | GlassTransmission | (0.12, 0, 0) | 90 degrees around x |

The file contains two vases side by side. The glass of the second one needs an effect that our shaders do not have: light that is bent on its way through the material.

**Update `VizEngine/src/VizEngine/Core/Model.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Model.h
+// Chapter 53: Systems Architecture — nodes: which mesh belongs where.
 
 #pragma once
 
 #include "VizEngine/Core.h"
 #include "Mesh.h"
 #include "Material.h"
+#include "Transform.h"
 #include <vector>
 #include <memory>
 #include <string>
...
     class VizEngine_API Model
     {
     public:
+        // A place in the model. It can hold meshes and be the parent of other nodes (Chapter 53)
+        struct Node
+        {
+            std::string Name;
+            int Parent = -1;       // Index of a node, -1 for none
+            Transform Local;       // Relative to the parent
+            size_t FirstMesh = 0;  // The meshes from FirstMesh on belong to the node
+            size_t MeshCount = 0;
+        };
+
         static std::unique_ptr<Model> LoadFromFile(const std::string& filepath);
 
         ~Model() = default;
...
         const std::vector<Material>& GetMaterials() const { return m_Materials; }
         const Material& GetMaterialForMesh(size_t meshIndex) const;
 
+        // Nodes (Chapter 53)
+        const std::vector<Node>& GetNodes() const { return m_Nodes; }
+
         const std::string& GetName() const { return m_Name; }
         bool IsValid() const { return !m_Meshes.empty(); }
 
...
         std::vector<std::shared_ptr<Mesh>> m_Meshes;
         std::vector<Material>              m_Materials;
         std::vector<size_t>                m_MeshMaterialIndices;
+        std::vector<Node>                  m_Nodes;
 
         static Material s_DefaultMaterial;
 
```

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
 #define TINYGLTF_NO_INCLUDE_STB_IMAGE_WRITE
 #include "tiny_gltf.h"
 #include "stb_image.h"
+#include "gtc/quaternion.hpp"
+#include "gtc/type_ptr.hpp"
 
 #include <cmath>
 #include <cstdint>
...
 
         void LoadMaterials(const tinygltf::Model& gltfModel);
         void LoadMeshes(const tinygltf::Model& gltfModel);
+        void LoadNodes(const tinygltf::Model& gltfModel);
         void LoadIndices(const tinygltf::Model& gltfModel,
                          const tinygltf::Accessor& accessor,
                          std::vector<unsigned int>& indices);
...
 
         // Multiple materials can reference the same texture — load each once.
         std::unordered_map<int, std::shared_ptr<Texture>> m_TextureCache;
+
+        // Where the meshes of each glTF mesh are in m_Meshes. A glTF mesh can become several of ours
+        struct MeshRange { size_t First; size_t Count; };
+        std::vector<MeshRange> m_MeshRanges;
     };
 
     //==========================================================================
...
         ModelLoader modelLoader(model.get(), filepath);
         modelLoader.LoadMaterials(gltfModel);  // fills m_Materials — must run before LoadMeshes
         modelLoader.LoadMeshes(gltfModel);
+        modelLoader.LoadNodes(gltfModel);
 
         VP_CORE_INFO("Loaded '{}': {} mesh(es)", model->m_Name, model->m_Meshes.size());
         return model;
...
     {
         for (const auto& gltfMesh : gltfModel.meshes)
         {
+            const size_t firstMesh = m_Model->m_Meshes.size();
+
             for (const auto& primitive : gltfMesh.primitives)
             {
                 // We only handle triangle primitives.
...
                 }
                 m_Model->m_MeshMaterialIndices.push_back(materialIndex);
             }
+
+            m_MeshRanges.push_back({ firstMesh, m_Model->m_Meshes.size() - firstMesh });
         }
     }
 
```

**Why ranges?** A glTF mesh can have several primitives, for example one per material, and each becomes a `Mesh` of ours. Others are skipped, because they have no triangles. So the mesh with number 2 in the file does not have to be number 2 in `m_Meshes`. We write down where each one begins and how many there are.

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
         }
     }
 
+    void Model::ModelLoader::LoadNodes(const tinygltf::Model& gltfModel)
+    {
+        auto& nodes = m_Model->m_Nodes;
+        const int nodeCount = static_cast<int>(gltfModel.nodes.size());
+        nodes.resize(nodeCount);
+
+        for (int i = 0; i < nodeCount; i++)
+        {
+            const auto& gltfNode = gltfModel.nodes[i];
+            Node& node = nodes[i];
+            node.Name = gltfNode.name.empty() ? "Node " + std::to_string(i) : gltfNode.name;
+
+            // A node has either a matrix or the three single parts. Missing parts change nothing
+            if (gltfNode.matrix.size() == 16)
+            {
+                node.Local = Transform::FromMatrix(glm::mat4(glm::make_mat4(gltfNode.matrix.data())));
+            }
+            else
+            {
+                if (gltfNode.rotation.size() == 4)
+                {
+                    // glTF stores a quaternion as x, y, z, w. The constructor of glm starts with w
+                    const auto& r = gltfNode.rotation;
+                    node.Local = Transform::FromMatrix(glm::mat4(glm::mat4_cast(glm::dquat(r[3], r[0], r[1], r[2]))));
+                }
+                if (gltfNode.translation.size() == 3)
+                    node.Local.Position = glm::vec3(glm::make_vec3(gltfNode.translation.data()));
+                if (gltfNode.scale.size() == 3)
+                    node.Local.Scale = glm::vec3(glm::make_vec3(gltfNode.scale.data()));
+            }
+
+            if (gltfNode.mesh >= 0 && gltfNode.mesh < static_cast<int>(m_MeshRanges.size()))
+            {
+                node.FirstMesh = m_MeshRanges[gltfNode.mesh].First;
+                node.MeshCount = m_MeshRanges[gltfNode.mesh].Count;
+            }
+
+            // The file lists the children of a node, we store the parent
+            for (int child : gltfNode.children)
+            {
+                if (child < 0 || child >= nodeCount || nodes[child].Parent != -1)
+                {
+                    VP_CORE_WARN("Node '{}' has an invalid child {}", node.Name, child);
+                    continue;
+                }
+                nodes[child].Parent = i;
+            }
+        }
+    }
+
     void Model::ModelLoader::LoadIndices(
         const tinygltf::Model& gltfModel,
         const tinygltf::Accessor& accessor,
```

**The rotation** is a quaternion: four numbers that describe a rotation without angles. We let glm make a matrix from it, and `FromMatrix()` gives us the angles. Be careful with the order. The file stores x, y, z, w, and the constructor of glm wants w first. If you mix them up, the glass is turned by 90 degrees around z and not around x.

**A matrix** is the other way to place a node. `Duck.glb` does it like this.

**The children** are turned around: the file says who the children of a node are, and we store who its parent is. A damaged file can name a child that does not exist, or name one twice. We skip it with a warning.

Now the scene needs a function that makes entities from the nodes:

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 #include "VizEngine/Core.h"
 #include "Components.h"
 #include "Camera.h"
+#include "Model.h"
 #include "Transform.h"
 #include <entt/entity/registry.hpp>
 #include <memory>
...
         // Add an entity with a Transform and a MeshRenderer. The handle stays correct when other entities are removed
         entt::entity Add(std::shared_ptr<Mesh> mesh, const std::string& name = "Object");
 
+        // Add a model with all its nodes, below one new entity (Chapter 53).
+        // Returns that new entity. Move it to move the whole model
+        entt::entity Add(const Model& model, const std::string& name);
+
         // Remove an entity and everything below it (Chapter 53). Does nothing if it is already gone
         void Remove(entt::entity entity);
         void Clear();
```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
         return entity;
     }
 
+    entt::entity Scene::Add(const Model& model, const std::string& name)
+    {
+        const entt::entity root = Create(name);
+        m_Registry.emplace<Transform>(root);
+
+        // First all entities, then the links: a node can come before its parent in the file
+        const auto& nodes = model.GetNodes();
+        std::vector<entt::entity> entities;
+        for (const Model::Node& node : nodes)
+        {
+            const entt::entity entity = Create(node.Name);
+            m_Registry.emplace<Transform>(entity, node.Local);
+            entities.push_back(entity);
+        }
+
+        for (size_t i = 0; i < nodes.size(); i++)
+        {
+            // The numbers of a node are relative to its parent already, so they stay as they are.
+            // SetParent() refuses a circle, which only a broken file has. Such a node goes below the root
+            const int parent = nodes[i].Parent;
+            if (parent < 0 || !SetParent(entities[i], entities[parent], false))
+                SetParent(entities[i], root, false);
+
+            // An entity has one mesh, so further meshes of a node need entities of their own
+            for (size_t k = 0; k < nodes[i].MeshCount; k++)
+            {
+                entt::entity entity = entities[i];
+                if (k > 0)
+                {
+                    entity = Create(nodes[i].Name + " " + std::to_string(k + 1));
+                    m_Registry.emplace<Transform>(entity);
+                    SetParent(entity, entities[i], false);
+                }
+
+                const size_t mesh = nodes[i].FirstMesh + k;
+                m_Registry.emplace<MeshRenderer>(entity, model.GetMeshes()[mesh], model.GetMaterialForMesh(mesh));
+            }
+        }
+        return root;
+    }
+
     void Scene::Remove(entt::entity entity)
     {
         if (!m_Registry.valid(entity)) return;
```

Here we need `keepWorld = false`. The numbers of a node are relative to its parent already.

A file can also contain a circle. `SetParent()` refuses the last link of it, and the node goes below the root of the model.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	void CreateVase()
 	{
 		auto model = VizEngine::Model::LoadFromFile("assets/gltf-samples/Models/GlassVaseFlowers/glTF-Binary/GlassVaseFlowers.glb");
-		if (!model || model->GetMeshCount() < 2)
+		if (!model)
 		{
 			VP_ERROR("Failed to load Glass Vase model!");
 			return;
 		}
 
+		// The parts keep their place below one entity, so this moves all of them (Chapter 53)
 		auto& registry = m_Scene.GetRegistry();
-		const glm::vec3 position(4.2f, -1.0f, -5.5f);
-		const float scale = 16.0f;
+		const entt::entity vase = m_Scene.Add(*model, "Flower Vase");
+		auto& transform = registry.get<VizEngine::Transform>(vase);
+		transform.Position = glm::vec3(4.2f, -1.0f, -5.5f);
+		transform.Scale = glm::vec3(16.0f);
 
-		// The file places its meshes with nodes, which our loader does not read. These are their values
-		const entt::entity flowersEntity = m_Scene.Add(model->GetMeshes()[0], "Flowers");
-		auto& flowers = registry.get<VizEngine::Transform>(flowersEntity);
-		flowers.Position = position + scale * glm::vec3(0.0016f, 0.0380f, -0.0022f);
-		flowers.Scale = glm::vec3(scale);
-		registry.get<VizEngine::MeshRenderer>(flowersEntity).Surface = model->GetMaterialForMesh(0);
-
-		const entt::entity vaseEntity = m_Scene.Add(model->GetMeshes()[1], "Vase");
-		auto& vase = registry.get<VizEngine::Transform>(vaseEntity);
-		vase.Position = position;
-		vase.Rotation.x = glm::radians(90.0f);
-		vase.Scale = glm::vec3(scale);
-		registry.get<VizEngine::MeshRenderer>(vaseEntity).Surface = model->GetMaterialForMesh(1);
+		// The file has a second vase, whose glass needs light transmission. Our shaders cannot do that
+		for (entt::entity part : m_Scene.GetChildren(vase))
+		{
+			const std::string& name = registry.get<VizEngine::Name>(part).Value;
+			if (name == "Flowers2" || name == "GlassTransmission")
+				m_Scene.Remove(part);
+		}
 	}
 
 	// Chapter 52: a sphere that glows, lights its surroundings and hovers, all on one entity
```

All typed numbers are gone, except for the place and the size of the whole vase. We remove the two parts that we cannot draw correctly.

`GetChildren()` returns a copy of the list. So we can remove entities while we go through it.

> [!NOTE]
> The duck and the water bottle still use their mesh directly. Each of them is a single mesh, and we gave it our own size and place in **Chapter 19** and **Chapter 42b**.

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

1. **Watch the lamp.** It circles the gold sphere and rises and falls at the same time. Look at the red cube: its side becomes brighter when the lamp comes around.

   | In front | Behind |
   |---|---|
   | ![The lamp hangs in front of the gold sphere and lights the marble floor there](../images/53-lamp-front.png) | ![The lamp is hidden behind the gold sphere. The duck, the side of the cube and the pyramid have a warm orange tint](../images/53-lamp-behind.png) |

2. **Look at the list** in **Scene Objects**. It says **Entities (19)**. **Flowers1** and **GlassAlpha** are below **Flower Vase**, and **Lamp** is below **Lamp Pivot**.

   ![The list Entities (19). Flowers1 and GlassAlpha are indented below Flower Vase, Lamp is indented below Lamp Pivot. Below it are the parts of Flowers1 with Parent: Flower Vase and a position of 0.002, 0.038, -0.002](../images/53-tree.png)

3. **Select Flower Vase and drag Position and Rotation.** Glass, flowers and shadow stay together. In the second picture, the position is (2.5, -0.4, -7.5) and the rotation around z is 29 degrees.

   | Start | Moved and turned |
   |---|---|
   | ![The vase with its flowers stands at the left edge of the marble floor](../images/53-vase-start.png) | ![The vase leans to the side in front of the bottle, and the flowers lean with it](../images/53-vase-moved.png) |

4. **Select Flowers1 and switch Active off, then do the same with Flower Vase.** Now switch **Flower Vase** on again. The glass comes back, the flowers do not: they are still switched off themselves. Switch them on.
5. **Select Lamp and set Parent to None.** It stays where it is at this moment, and only goes up and down. Its **Position** now shows a place in the world. Set the parent to **Lamp Pivot** again.
6. **Select Cube and set Parent to Lamp Pivot.** The cube circles around the gold sphere too. It even goes through the vase, because nothing in our engine stops it. Set it back to **None**.
7. **Select Camera and set Parent to Lamp Pivot.** You circle around the scene, and you can still fly and look around. Set it back to **None**.
8. **Select Lamp Pivot and press Delete Object.** The lamp and its light are gone too.

---

## What Does It Cost?

We measured `UpdateWorldTransforms()` with 10,000 entities in chains of ten, in a Release build on a Ryzen 9 7950X3D:

| What moved since the last frame | Time |
|---|---|
| Nothing | 0.20 ms |
| One entity in 100 | 0.24 ms |
| Everything | 0.57 ms |

The comparison saves about two thirds of the time when a scene stands still. What remains is the walk through the tree itself. For the 19 entities of the Sandbox, none of this can be measured. The reason to do it now is that all later systems build on it.

---

## Limits of the Method

- **A `Transform` cannot store every matrix.** If a parent is larger in one direction and also turned, a turned child below it becomes slanted. The passes draw this correctly, because they use the matrix. But if you attach an object to such a parent, or detach it from one, `FromMatrix()` has to leave the slant out, and the object changes its shape. Use the same scale for all three axes of a parent.
- **The result is as old as the last call.** If you change a `Transform` after `UpdateWorldTransforms()`, you see it in the next frame. This is the case for everything in the panel. An entity that is created there also appears one frame later.
- **Nothing checks the order of the systems.** It is written down once, in `OnUpdate()`, and a wrong order gives no message.
- **The sun and the instanced cubes cannot have a parent.** They have no `Transform`.
- **`Hover` remembers a height in units of the parent.** If you change the parent while it runs and then switch `Hover` off, the object does not come back to its exact start.
- **Deleting has no undo.** One click removes a whole branch.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| All objects are gone, and the instanced cubes appear although they are switched off | Nobody calls `UpdateWorldTransforms()`, so no entity has a `WorldTransform` or is marked `Inactive` | Call it at the end of the systems in `OnUpdate()` |
| Moving objects are slightly behind, most visible when the camera moves with them | The system runs before the animation | Call it after everything that changes a `Transform` |
| An attached object is far away or huge | Its numbers were meant for the world, but `keepWorld` is `false` | Leave it `true`, or give numbers that are relative to the parent |
| An object sits at the right place, but turns around the wrong point | `Spin` turns an entity around its own origin | Put `Spin` on a parent without a mesh, like the pivot of the lamp |
| Left and right are swapped after a change in `Camera` | The right side was taken from +X of the matrix | Use the cross product of forward and up |
| Shadows and ambient occlusion are wrong when the camera has a parent | The axes of the view matrix contain the scale of the parent | Normalize them, as `SetWorldMatrix()` does |
| A part of a glTF model is turned in the wrong direction | The quaternion was read in the order w, x, y, z | The file stores x, y, z, w |
| A part has the mesh of another part | The number of a glTF mesh was used as an index into `GetMeshes()` | Use `FirstMesh` and `MeshCount` of the node |
| Assertion in `sparse_set.hpp`, "Set does not contain entity" | A reference or a handle was used after `destroy()`, or an entity has no `Name` | Use `try_get()` where a component can be missing |

---

## Milestone

**Chapter 53 Complete — Systems Architecture**

At this point, your engine has:

**A scene that is a tree**, in which an object, a light or a camera can follow any other entity.

**One place that calculates world matrices**, and passes that only read them.

**Systems in an order with a reason**: who writes data runs before who reads it.

**Models with their nodes**, so the parts of a file are where their author put them.

This completes **Part XIII: Entity-Component System**.

---

## Exercises

1. **Find the slant.** Write a function that says whether a world matrix is slanted: the axes of its first three columns are no longer at right angles. Let `SetParent()` log a warning if it has to leave a slant out. *Check:* make a parent larger in one direction, turn a child below it, and detach the child. The warning comes, and it does not come with an even scale.
2. **What am I deleting?** Show the number of entities that go too next to **Delete Object**. Count the whole branch, not only the children. *Check:* the pivot of the lamp and an object without children must show the right numbers.

---

## What's Next

Our engine has grown. A frame consists of many passes, framebuffers and systems, and when something is wrong, we search for it with log messages and by leaving things out.

**Chapter 54: Debug and Release Builds** gives the engine better tools for this.

> **Next:** [Chapter 54: Debug and Release Builds](54_DebugAndReleaseBuilds.md)

> **Previous:** [Chapter 52: Core Components](52_CoreComponents.md)

> **Index:** [Table of Contents](INDEX.md)
