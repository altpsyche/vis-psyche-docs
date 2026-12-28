\newpage

# Chapter 69: Scene Hierarchy

The editor shows a scene, but not what is in it. In this chapter, it gets a panel with all entities as a tree. You can search them, select one or several, switch them off, and drag them to another parent or to another place in the order.

---

## Introduction

Open the street in the editor and try to find out how many lamps it has. You can fly along the street and count. Or you can open the scene file in a text editor, which is what we wanted to get away from.

The Sandbox has had a list of its objects since **Chapter 51**, and it is indented since **Chapter 53**. Could we copy it? It has about ten lines of code, and three problems:

- **It draws everything.** The street has 468 entities, and the list has 468 lines. Nobody wants to see each window of each house, and each line costs time, visible or not.
- **It selects one entity, by its handle.** After a new build of the game, the scene comes back with other handles (**Chapter 67f**), and the selection points to nothing, or to something else.
- **It cannot change the order.** A new entity is the last one, forever.

A tree with branches that open and close seems to be easy. ImGui has `TreeNode()`, and with a function that calls itself for each child, we would be done in an hour. The trouble begins with the second click. You select a lamp, hold Shift, and click on another one twenty lines below. *Everything between them* should be selected. But what is between two nodes of a tree? It depends on which branches are open, on the search, and on how the lines are sorted. A function that calls itself knows only the node where it is.

**This chapter's solution** is to make a list first and to draw it afterwards. "Between" is easy in a list. So is "only the lines that fit into the panel", and "the line above".

The idea to keep from this chapter:

> **A tree on the screen is a list of lines. Make the list first, and everything else becomes simple.**

---

## What We're Building

![The editor with the street at night. At the left is the new panel: a tree with an icon, a name, a kind and an eye in each line. A lamp is open, its light is selected, and orange lines in the picture show the range of this light](../images/69-hierarchy.png)

| Class / File | Description |
|---|---|
| **Scene** update | `Place()`, for the order of children and of roots. |
| **Selection** | New. Which entities are selected, as IDs. |
| **HierarchyLines** | New. Turns the scene into the lines of the tree, with search and sorting. |
| **SceneEditing** | New. Moves entities, or says why that is impossible. |
| **HierarchyTests.cpp** | New. Fifteen tests. |
| **Icons.h** and a font | New. Icons that are letters. |
| **HierarchyPanel** | New. Draws the lines, and understands mouse and keyboard. |
| **Layout**, **ViewportPanel**, **EditorApp** update | A place for the panel, and the outline for the selected entity. |

---

## Background

### Who knows what

```mermaid
flowchart LR
    A["Scene"] -->|"ListLines()"| B["List of lines"]
    B --> C["HierarchyPanel"]
    C -->|"IDs"| D["Selection"]
    D -->|"entities"| E["Viewport"]
    C -->|"MoveEntities()"| A
```

The list is made again in each frame. That sounds wasteful, but it means that nobody has to tell the panel that something has changed. The alternative is a list that is kept, and a message for each entity that is created, removed, renamed or moved, by the editor or by a new build of the game. One forgotten message, and the tree shows something that does not exist. We measure the cost at the end of the chapter.

The selection does not belong to the panel. The viewport needs it too, and so will everything that works on "the selected entity". And it does not belong to the scene either, because a game has no selection.

### The rules of selecting

You know these rules, although nobody has ever explained them to you:

| Input | Effect |
|---|---|
| Click | Only this one |
| Ctrl + click | This one too, or not any more |
| Shift + click | Everything from the last click up to here |
| Up, Down | Only the next one |
| Shift + Up, Down | One more, or one less |
| Ctrl + A, Escape | Everything, nothing |
| Click on one of several, and drag | All of them are dragged |
| Click on one of several, and let go | Only this one |

The last two are the difficult ones. When the button goes *down*, nobody knows yet which of the two it will be, so the selection must not change before the button goes up.

ImGui can do all this. It does not know our entities, so it sends **requests**: "select from this line to that one", "clear everything". We answer them in our selection. For "from here to there", it needs exactly what we have: a list in which we can find both ends.

### Children are a list, roots are numbers

The children of an entity are connected to each other by `Previous` and `Next` (**Chapter 53**). To put one of them somewhere else, we take it out of the chain, and close the chain at its new place.

Roots have no chain, because a chain needs a `Hierarchy`, and most roots have none. They have a number, `Order`, that counts up when an entity is created (**Chapter 59**). To move a root, we could look for a number between its new neighbors. But between 7 and 8, there is none. So the roots exchange the numbers that they have:

| | Sun | Duck | Cube | Lamp |
|---|---|---|---|---|
| Before | 2 | 7 | 8 | 12 |
| **Lamp** goes before **Duck** | 2 | 8 | 12 | 7 |

The same four numbers are in use, so an entity with a parent keeps its place in case it becomes a root again, and a new entity still comes last.

And the scene file? It needs no change. It lists the entities in the order of the tree, and loading creates them in this order.

---

## Step 1: A Place Among Others

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
         // Returns false if this is not possible, for example below one of its own children,
         // or for a part of a prefab copy that would leave the copy (Chapter 60)
         bool SetParent(entt::entity child, entt::entity parent, bool keepWorld = true);
+
+        // SetParent(), and also the place among the children of the parent, or among the roots (Chapter 69).
+        // before: the one that comes next, which must be there already. entt::null: the entity becomes the last one.
+        // Without a Transform, an entity can only change its place among the roots.
+        // Returns false if SetParent() does, or if an entity of the scene would come before a part
+        // of a prefab copy, because no file could say that
+        bool Place(entt::entity entity, entt::entity parent, entt::entity before, bool keepWorld = true);

         // The name of the entity in files (Chapter 59). It gets one now if it has none,
         // because somebody has created it directly in the registry
```

`SetParent()` put a new child at the end of the chain. This code moves into a function of its own, which can also put it before another child:

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
         links.Parent = links.Previous = links.Next = entt::null;
     }

+    // Put an entity without a parent into the list of the children. before entt::null: at the end (Chapter 69)
+    static void Link(entt::registry& registry, entt::entity entity, entt::entity parent, entt::entity before)
+    {
+        auto& parentLinks = registry.get_or_emplace<Hierarchy>(parent);
+        auto& links = registry.get_or_emplace<Hierarchy>(entity);
+
+        links.Parent = parent;
+        links.Next = before;
+        links.Previous = before != entt::null ? registry.get<Hierarchy>(before).Previous : parentLinks.LastChild;
+
+        if (links.Previous != entt::null)
+            registry.get<Hierarchy>(links.Previous).Next = entity;
+        else
+            parentLinks.FirstChild = entity;
+
+        if (before != entt::null)
+            registry.get<Hierarchy>(before).Previous = entity;
+        else
+            parentLinks.LastChild = entity;
+    }
+
     // EnTT calls this before a Hierarchy goes away, also when somebody destroys the entity
     // through the registry. No other entity may keep a link to it
     static void OnHierarchyDestroyed(entt::registry& registry, entt::entity entity)
...
         if (parent != entt::null)
         {
             parentWorld = ComputeWorldMatrix(parent);
-
-            // Append it to the children of the parent
-            auto& parentLinks = m_Registry.get_or_emplace<Hierarchy>(parent);
-            auto& childLinks = m_Registry.get_or_emplace<Hierarchy>(child);
-            childLinks.Parent = parent;
-            childLinks.Previous = parentLinks.LastChild;
-            if (parentLinks.LastChild != entt::null)
-                m_Registry.get<Hierarchy>(parentLinks.LastChild).Next = child;
-            else
-                parentLinks.FirstChild = child;
-            parentLinks.LastChild = child;
+            Link(m_Registry, child, parent, entt::null);
         }

         // world = parentWorld * local. A parent with a scale of 0 has no inverse
         if (keepWorld && glm::determinant(parentWorld) != 0.0f)
             m_Registry.get<Transform>(child) = Transform::FromMatrix(glm::inverse(parentWorld) * world);
         SkipSmoothing(child);  // The old places were relative to the old parent (Chapter 63b)
+        return true;
+    }
+
+    bool Scene::Place(entt::entity entity, entt::entity parent, entt::entity before, bool keepWorld)
+    {
+        if (!m_Registry.valid(entity)) return false;
+        if (before != entt::null)
+        {
+            if (!m_Registry.valid(before) || before == entity || GetParent(before) != parent) return false;
+            if (m_Registry.all_of<PrefabPart>(before) && !m_Registry.all_of<PrefabPart>(entity)) return false;
+        }
+
+        // SetParent() refuses an entity without a Transform, even if nothing changes
+        if (GetParent(entity) != parent && !SetParent(entity, parent, keepWorld)) return false;
+
+        if (parent != entt::null)
+        {
+            Unlink(m_Registry, entity);
+            Link(m_Registry, entity, parent, before);
+            return true;
+        }
+
+        // The roots have no list, only numbers. They exchange those that they have, so the others keep their order
+        GetID(entity);
+        if (before != entt::null)
+            GetID(before);
+        std::vector<entt::entity> roots = GetRoots();
+        std::vector<uint64_t> orders;
+        for (entt::entity root : roots)
+            orders.push_back(m_Registry.get<Identity>(root).Order);
+
+        roots.erase(std::find(roots.begin(), roots.end(), entity));
+        roots.insert(std::find(roots.begin(), roots.end(), before), entity);  // The end, if there is no "before"
+        for (size_t i = 0; i < roots.size(); i++)
+            m_Registry.get<Identity>(roots[i]).Order = orders[i];
         return true;
     }

```

**Why does `Place()` not simply call `SetParent()` each time?** An `Environment` has no `Transform`, and `SetParent()` refuses such an entity, even if its parent stays the same. But the sky should be able to go to the top of the list too.

**The parts of a prefab come first.** The scene file has only a link for a copy of a prefab (**Chapter 60**). What is inside comes from the prefab file, and what we attach to it comes afterwards. If we allowed another order, it would be gone after the next loading. So `Place()` refuses it.

---

## Step 2: The Selection

**Create `Editor/src/Core/Selection.h`:**

```cpp
// Editor/src/Core/Selection.h
// Chapter 69: Scene Hierarchy — which entities are selected.

#pragma once

#include <VizEngine/Core/Scene.h>

#include <cstdint>
#include <map>
#include <vector>

namespace Editor
{
	/**
	 * Remembers IDs, not entities. After a new build of the game, the scene comes again with the same IDs
	 * and other entities (Chapter 67f), and the selection still fits.
	 */
	class Selection
	{
	public:
		void Clear() { m_IDs.clear(); }

		/** The entity that comes last is the main one, also if it was selected before. */
		void Add(const VizEngine::UUID& id) { m_IDs[id] = m_Next++; }
		void Remove(const VizEngine::UUID& id) { m_IDs.erase(id); }

		bool Contains(const VizEngine::UUID& id) const { return m_IDs.contains(id); }
		size_t GetCount() const { return m_IDs.size(); }

		/** Finds the entities and forgets IDs that are gone. Once per frame, and after loading. */
		void Update(const VizEngine::Scene& scene);

		/** As of the last Update(). entt::null if nothing is selected. */
		entt::entity GetMain() const { return m_Main; }

		std::vector<entt::entity> GetEntities(const VizEngine::Scene& scene) const;

		/**
		 * The selected entities in the order of the scene. Without those below another selected one,
		 * because they go wherever that one goes.
		 */
		std::vector<entt::entity> GetOutermost(const VizEngine::Scene& scene) const;

	private:
		std::map<VizEngine::UUID, uint64_t> m_IDs;  // With a number that says which one came later
		uint64_t m_Next = 0;
		entt::entity m_Main = entt::null;
	};
}
```

An ID with a number that counts up is enough. We know whether an entity is selected, and which one came last. This last one is the **main** entity. Some things exist only once, such as the outline, and they belong to the main one.

**Create `Editor/src/Core/Selection.cpp`:**

```cpp
// Editor/src/Core/Selection.cpp

#include "Selection.h"

#include <VizEngine/Core/Components.h>

namespace Editor
{
	void Selection::Update(const VizEngine::Scene& scene)
	{
		m_Main = entt::null;
		if (m_IDs.empty()) return;

		// One way through all entities. Scene::Find() would go it again for each ID
		std::map<VizEngine::UUID, uint64_t> found;
		uint64_t last = 0;
		for (auto [entity, identity] : scene.GetRegistry().view<VizEngine::Identity>().each())
		{
			const auto id = m_IDs.find(identity.ID);
			if (id == m_IDs.end()) continue;
			found.insert(*id);
			if (m_Main == entt::null || id->second > last)
			{
				m_Main = entity;
				last = id->second;
			}
		}
		m_IDs = std::move(found);
	}

	std::vector<entt::entity> Selection::GetEntities(const VizEngine::Scene& scene) const
	{
		std::vector<entt::entity> result;
		for (auto [entity, identity] : scene.GetRegistry().view<VizEngine::Identity>().each())
		{
			if (Contains(identity.ID))
				result.push_back(entity);
		}
		return result;
	}

	std::vector<entt::entity> Selection::GetOutermost(const VizEngine::Scene& scene) const
	{
		std::vector<entt::entity> result;
		const auto visit = [&](const auto& self, entt::entity entity) -> void
		{
			const auto* identity = scene.GetRegistry().try_get<VizEngine::Identity>(entity);
			if (identity && Contains(identity->ID))
			{
				result.push_back(entity);
				return;
			}
			for (entt::entity child : scene.GetChildren(entity))
				self(self, child);
		};
		for (entt::entity root : scene.GetRoots())
			visit(visit, root);
		return result;
	}
}
```

**Why not `Scene::Find()`?** It goes through all entities for one ID. With 6000 selected ones in a scene of 6000, this would be 36 million steps per frame. `Update()` turns the question around: it goes through all entities once, and asks for each one whether it is selected.

**Why the outermost ones?** Select a house and a window in it, and drag both somewhere else. If we moved both, the window would no longer be in the house. The window is already on its way, because its parent is.

---

## Step 3: A Tree Is a List

**Create `Editor/src/Core/HierarchyLines.h`:**

```cpp
// Editor/src/Core/HierarchyLines.h
// Chapter 69: Scene Hierarchy — the tree of the scene as a list of lines.

#pragma once

#include <VizEngine/Core/Scene.h>

#include <set>
#include <string>
#include <vector>

namespace Editor
{
	enum class EntityKind { Empty, Prefab, Camera, Sun, Light, Sky, Mesh, Other };

	/** What an entity is mainly. An object can be a mesh and a light, but it has only one icon. */
	EntityKind GetKind(const VizEngine::Scene& scene, entt::entity entity);

	/** The same as a word. For Other, it is the name of a component, such as "Door". */
	std::string GetKindName(const VizEngine::Scene& scene, entt::entity entity);

	/** "(no name)" if it has none, because a file can leave it out (Chapter 59). */
	std::string GetName(const VizEngine::Scene& scene, entt::entity entity);

	/** All entities below this one. */
	int CountBelow(const VizEngine::Scene& scene, entt::entity entity);

	enum class LineOrder { Scene, Name, Kind };

	/** What the tree lists, and in which order. */
	struct LineOptions
	{
		int Order = 0;  // LineOrder, as a list in the preferences needs it
		bool ShowParts = true;
		bool ShowDisabled = true;
		bool ShowTransient = true;
	};

	struct HierarchyLine
	{
		entt::entity Entity = entt::null;
		VizEngine::UUID ID;
		int Depth = 0;
		bool HasChildren = false;  // That the tree would show
		bool IsOpen = false;
		bool IsMatch = true;       // False: only here because the search has found something below it
	};

	/**
	 * From the top to the bottom of the tree, without what is in a closed branch.
	 * @param open The IDs of the open branches
	 * @param search Words that all have to be in the name, the kind or the components. Empty: no search.
	 * A search opens each branch in which it finds something
	 */
	std::vector<HierarchyLine> ListLines(VizEngine::Scene& scene, const LineOptions& options,
		const std::set<VizEngine::UUID>& open, const std::string& search);

	/** Open everything above the entity, so that it gets a line. */
	void OpenTo(VizEngine::Scene& scene, entt::entity entity, std::set<VizEngine::UUID>& open);

	/** Open or close the entity and everything below it. */
	void OpenBranch(VizEngine::Scene& scene, entt::entity entity, std::set<VizEngine::UUID>& open, bool isOpen);
}
```

First, what we want to say about one entity:

**Create `Editor/src/Core/HierarchyLines.cpp`:**

```cpp
// Editor/src/Core/HierarchyLines.cpp

#include "HierarchyLines.h"

#include <VizEngine/Core/ComponentRegistry.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Light.h>

#include <algorithm>
#include <cctype>
#include <sstream>

namespace Editor
{
	using VizEngine::ComponentRegistry;
	using VizEngine::ComponentType;
	using VizEngine::Scene;

	// Name and Transform are in nearly all entities, so they say nothing
	static bool IsSpecial(const ComponentType& type)
	{
		return type.InInspector && type.Saved && type.Name != "Name" && type.Name != "Transform";
	}

	static const ComponentType* FindSpecial(const entt::registry& registry, entt::entity entity)
	{
		for (const ComponentType& type : ComponentRegistry::GetAll())
		{
			if (IsSpecial(type) && type.Has(registry, entity)) return &type;
		}
		return nullptr;
	}

	EntityKind GetKind(const Scene& scene, entt::entity entity)
	{
		const entt::registry& registry = scene.GetRegistry();
		if (registry.all_of<VizEngine::PrefabCopy>(entity)) return EntityKind::Prefab;
		if (registry.all_of<VizEngine::CameraLens>(entity)) return EntityKind::Camera;
		if (registry.all_of<VizEngine::DirectionalLight>(entity)) return EntityKind::Sun;
		if (registry.all_of<VizEngine::PointLight>(entity)) return EntityKind::Light;
		if (registry.all_of<VizEngine::Environment>(entity)) return EntityKind::Sky;
		if (registry.all_of<VizEngine::MeshRenderer>(entity)) return EntityKind::Mesh;
		return FindSpecial(registry, entity) ? EntityKind::Other : EntityKind::Empty;
	}

	std::string GetKindName(const Scene& scene, entt::entity entity)
	{
		switch (GetKind(scene, entity))
		{
			case EntityKind::Prefab: return "Prefab";
			case EntityKind::Camera: return entity == scene.GetActiveCamera() ? "Active Camera" : "Camera";
			case EntityKind::Sun: return "Sun";
			case EntityKind::Light: return "Light";
			case EntityKind::Sky: return "Sky";
			case EntityKind::Mesh: return "Mesh";
			case EntityKind::Other: return FindSpecial(scene.GetRegistry(), entity)->Name;
			case EntityKind::Empty: break;
		}
		return "Empty";
	}

	std::string GetName(const Scene& scene, entt::entity entity)
	{
		const auto* name = scene.GetRegistry().try_get<VizEngine::Name>(entity);
		return name && !name->Value.empty() ? name->Value : "(no name)";
	}

	int CountBelow(const Scene& scene, entt::entity entity)
	{
		int count = 0;
		for (entt::entity child : scene.GetChildren(entity))
			count += 1 + CountBelow(scene, child);
		return count;
	}

	// Only the letters A to Z. Other alphabets have to be written as they are
	static std::string ToLower(std::string text)
	{
		std::transform(text.begin(), text.end(), text.begin(), [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
		return text;
	}
```

An entity has no type. It is what its components make of it (**Chapter 52**), so "kind" is only our opinion about what matters most. The order of the questions is the decision. A lamp from a prefab file is a prefab first, because the user has to treat it like one.

For a component of the game, the kind is its name. An entity with only a `Door` is a "Door", and the editor has never heard of doors.

Now the list itself:

**Continue `Editor/src/Core/HierarchyLines.cpp`:**

```cpp
	// =========================================================================
	// The List
	// =========================================================================

	namespace
	{
		// What all calls for one list have in common
		struct Lister
		{
			Scene& TheScene;
			const LineOptions& Options;
			const std::set<VizEngine::UUID>& Open;
			std::vector<std::string> Words;
			std::vector<HierarchyLine> Lines;

			// Without what the options hide. What is below a hidden part of a copy moves up to its place,
			// because it belongs to the scene
			void AddListed(const std::vector<entt::entity>& entities, std::vector<entt::entity>& listed) const
			{
				const entt::registry& registry = TheScene.GetRegistry();
				for (entt::entity entity : entities)
				{
					if (!Options.ShowDisabled && registry.all_of<VizEngine::Disabled>(entity)) continue;
					if (!Options.ShowTransient && registry.all_of<VizEngine::Transient>(entity)) continue;
					if (!Options.ShowParts && registry.all_of<VizEngine::PrefabPart>(entity))
						AddListed(TheScene.GetChildren(entity), listed);
					else
						listed.push_back(entity);
				}
			}

			std::vector<entt::entity> GetListed(const std::vector<entt::entity>& entities) const
			{
				std::vector<entt::entity> listed;
				AddListed(entities, listed);
				if (Options.Order == static_cast<int>(LineOrder::Scene)) return listed;

				// Each key only once, and equal ones stay in the order of the scene
				std::vector<std::pair<std::string, entt::entity>> sorted;
				for (entt::entity entity : listed)
				{
					std::string key = ToLower(GetName(TheScene, entity));
					if (Options.Order == static_cast<int>(LineOrder::Kind))
						key = GetKindName(TheScene, entity) + '\n' + key;
					sorted.push_back({ std::move(key), entity });
				}
				std::stable_sort(sorted.begin(), sorted.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
				for (size_t i = 0; i < sorted.size(); i++)
					listed[i] = sorted[i].second;
				return listed;
			}

			bool IsMatch(entt::entity entity) const
			{
				if (Words.empty()) return true;
				std::string text = GetName(TheScene, entity) + '\n' + GetKindName(TheScene, entity);
				for (const ComponentType& type : ComponentRegistry::GetAll())
				{
					if (IsSpecial(type) && type.Has(TheScene.GetRegistry(), entity))
						text += '\n' + type.Name;
				}
				text = ToLower(text);
				return std::all_of(Words.begin(), Words.end(), [&](const std::string& word) { return text.find(word) != std::string::npos; });
			}

			void Add(const std::vector<entt::entity>& entities, int depth)
			{
				for (entt::entity entity : entities)
				{
					const std::vector<entt::entity> children = GetListed(TheScene.GetChildren(entity));
					const VizEngine::UUID id = TheScene.GetID(entity);
					const size_t index = Lines.size();
					const bool isMatch = IsMatch(entity);
					Lines.push_back({ entity, id, depth, !children.empty(), Open.contains(id), isMatch });
					if (Words.empty())
					{
						if (Lines[index].IsOpen)
							Add(children, depth + 1);
						continue;
					}

					// The search decides afterwards: this line is only needed if there is something in it or below
					Add(children, depth + 1);
					Lines[index].HasChildren = Lines[index].IsOpen = Lines.size() > index + 1;
					if (!isMatch && !Lines[index].HasChildren)
						Lines.pop_back();
				}
			}
		};
	}

	std::vector<HierarchyLine> ListLines(Scene& scene, const LineOptions& options, const std::set<VizEngine::UUID>& open, const std::string& search)
	{
		Lister lister{ scene, options, open, {}, {} };
		std::istringstream stream(ToLower(search));
		for (std::string word; stream >> word;)
			lister.Words.push_back(word);
		lister.Add(lister.GetListed(scene.GetRoots()), 0);
		return std::move(lister.Lines);
	}

	void OpenTo(Scene& scene, entt::entity entity, std::set<VizEngine::UUID>& open)
	{
		if (!scene.GetRegistry().valid(entity)) return;
		for (entt::entity parent = scene.GetParent(entity); parent != entt::null; parent = scene.GetParent(parent))
			open.insert(scene.GetID(parent));
	}

	void OpenBranch(Scene& scene, entt::entity entity, std::set<VizEngine::UUID>& open, bool isOpen)
	{
		if (isOpen)
			open.insert(scene.GetID(entity));
		else
			open.erase(scene.GetID(entity));
		for (entt::entity child : scene.GetChildren(entity))
			OpenBranch(scene, child, open, isOpen);
	}
}
```

**The search decides afterwards.** If you search for "lamp", you also want to see where the lamp is. So all its parents stay, with `IsMatch` false. But when we are at the parent, we do not know yet what is below it. We add its line, look at the children, and take the line away again if nothing has come after it.

**What is hidden, and what is not?** If you hide the parts of prefabs, a lamp that you have attached to one of these parts must not disappear with it, because it belongs to your scene. It moves up in the tree. With an entity that is switched off, it is the other way round: everything below it is off too, so the whole branch goes.

---

## Step 4: What May Move

**Create `Editor/src/Core/SceneEditing.h`:**

```cpp
// Editor/src/Core/SceneEditing.h
// Chapter 69: Scene Hierarchy — changes of the tree, and why some are impossible.

#pragma once

#include <VizEngine/Core/Scene.h>

#include <string>
#include <vector>

namespace Editor
{
	/** Why nobody can change this entity here. Empty if it is possible. */
	std::string CheckChange(const VizEngine::Scene& scene, entt::entity entity);

	/**
	 * Why these entities cannot go to this place. Empty if they can.
	 * @param before Comes after them. It is a child of the parent, or a root if there is no parent. entt::null: the end
	 */
	std::string CheckMove(const VizEngine::Scene& scene, const std::vector<entt::entity>& entities, entt::entity parent, entt::entity before);

	/** Either all of them move and stay in this order, or none. Returns what CheckMove() says. */
	std::string MoveEntities(VizEngine::Scene& scene, const std::vector<entt::entity>& entities, entt::entity parent, entt::entity before, bool keepWorld);
}
```

The functions return a sentence instead of `false`, as in **Chapter 67e**. Whoever drags something and sees that it does not work wants to know why.

**Create `Editor/src/Core/SceneEditing.cpp`:**

```cpp
// Editor/src/Core/SceneEditing.cpp

#include "SceneEditing.h"
#include "HierarchyLines.h"

#include <VizEngine/Core/Components.h>

#include <algorithm>

namespace Editor
{
	using VizEngine::Scene;

	std::string CheckChange(const Scene& scene, entt::entity entity)
	{
		if (scene.GetRegistry().all_of<VizEngine::PrefabPart>(entity))
			return "\"" + GetName(scene, entity) + "\" belongs to a prefab. A scene does not save changes of the parts of a copy.";
		return "";
	}

	std::string CheckMove(const Scene& scene, const std::vector<entt::entity>& entities, entt::entity parent, entt::entity before)
	{
		const entt::registry& registry = scene.GetRegistry();
		if (parent != entt::null && !registry.all_of<VizEngine::Transform>(parent))
			return "\"" + GetName(scene, parent) + "\" has no Transform, so nothing can be below it.";

		// Otherwise something would disappear with the next saving
		for (entt::entity above = parent; above != entt::null; above = scene.GetParent(above))
		{
			if (registry.all_of<VizEngine::Transient>(above))
				return "\"" + GetName(scene, above) + "\" is made by code and not saved, and neither is anything below it.";
		}
		if (before != entt::null && registry.all_of<VizEngine::PrefabPart>(before))
			return "The parts of a prefab always come first.";

		for (entt::entity entity : entities)
		{
			if (const std::string fault = CheckChange(scene, entity); !fault.empty()) return fault;
			if (parent == entity || (parent != entt::null && scene.IsBelow(parent, entity)))
				return "\"" + GetName(scene, entity) + "\" cannot be below itself.";
			if (parent != entt::null && !registry.all_of<VizEngine::Transform>(entity))
				return "\"" + GetName(scene, entity) + "\" has no Transform, so it cannot be below something.";
		}
		return "";
	}

	std::string MoveEntities(Scene& scene, const std::vector<entt::entity>& entities, entt::entity parent, entt::entity before, bool keepWorld)
	{
		const std::string fault = CheckMove(scene, entities, parent, before);
		if (!fault.empty()) return fault;

		// The next one can be on its way too. Then it is the first one after it that stays
		const std::vector<entt::entity> siblings = parent != entt::null ? scene.GetChildren(parent) : scene.GetRoots();
		auto next = std::find(siblings.begin(), siblings.end(), before);
		while (next != siblings.end() && std::find(entities.begin(), entities.end(), *next) != entities.end())
			++next;
		before = next != siblings.end() ? *next : entt::null;

		for (entt::entity entity : entities)
			scene.Place(entity, parent, before, keepWorld);
		return "";
	}
}
```

**All or none.** `CheckMove()` looks at all entities before the first one moves. Otherwise, four of seven would be at the new place, and three at the old one.

**The place can be on its way too.** Select A and C in the list A, B, C, and drop them before A. "Before A" makes no sense if A itself leaves. So we look for the next one that stays, which is B.

---

## Step 5: Tests

Nothing up to here has drawn anything. That was on purpose: `EditorCore` needs no window, and neither do the tests.

**Update `Editor/CMakeLists.txt`:**

```diff
 add_library(EditorCore STATIC
     src/Core/EditorCamera.cpp
     src/Core/EditorCamera.h
+    src/Core/HierarchyLines.cpp
+    src/Core/HierarchyLines.h
     src/Core/IdleTimer.h
     src/Core/Layout.cpp
     src/Core/Layout.h
...
     src/Core/RenderingOptions.h
     src/Core/SceneDocument.cpp
     src/Core/SceneDocument.h
+    src/Core/SceneEditing.cpp
+    src/Core/SceneEditing.h
+    src/Core/Selection.cpp
+    src/Core/Selection.h
     src/Core/Style.cpp
     src/Core/Style.h
     src/Core/Theme.cpp
```

**Create `Tests/src/HierarchyTests.cpp`:**

```cpp
// Tests/src/HierarchyTests.cpp
// Chapter 69: Scene Hierarchy — the order of entities, the lines of the tree, and the selection.

#include <doctest.h>

#include <Core/HierarchyLines.h>
#include <Core/SceneEditing.h>
#include <Core/Selection.h>

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/Prefab.h>
#include <VizEngine/Core/SceneFile.h>

#include <filesystem>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

// House(Door Lamp) Tree Sky, where only the sky has no Transform
struct HierarchyFixture
{
	Scene TestScene;
	entt::registry& Registry = TestScene.GetRegistry();
	entt::entity House = Add("House");
	entt::entity Door = Add("Door", House);
	entt::entity Lamp = Add("Lamp", House);
	entt::entity Tree = Add("Tree");
	entt::entity Sky = TestScene.Create("Sky");
	LineOptions Options;
	std::set<UUID> Open;
	Selection Selected;

	HierarchyFixture()
	{
		Registry.emplace<PointLight>(Lamp);
		Registry.emplace<Environment>(Sky);
	}

	entt::entity Add(const char* name, entt::entity parent = entt::null)
	{
		const entt::entity entity = TestScene.Create(name);
		Registry.emplace<Transform>(entity);
		TestScene.SetParent(entity, parent, false);
		return entity;
	}

	void Select(entt::entity entity)
	{
		Selected.Add(TestScene.GetID(entity));
		Selected.Update(TestScene);
	}

	// Such as "House -Door -Lamp Tree Sky"
	std::string Lines(const std::string& search = "")
	{
		std::string text;
		for (const HierarchyLine& line : ListLines(TestScene, Options, Open, search))
			text += (text.empty() ? "" : " ") + std::string(line.Depth, '-') + GetName(TestScene, line.Entity) + (line.IsMatch ? "" : "?");
		return text;
	}

	std::string All()
	{
		for (entt::entity root : TestScene.GetRoots())
			OpenBranch(TestScene, root, Open, true);
		return Lines();
	}
};

// =============================================================================
// Scene::Place()
// =============================================================================

TEST_CASE_FIXTURE(HierarchyFixture, "Children change their order")
{
	const entt::entity roof = Add("Roof", House);
	CHECK(TestScene.Place(roof, House, Door));
	CHECK(All() == "House -Roof -Door -Lamp Tree Sky");
	CHECK(TestScene.Place(roof, House, Lamp));
	CHECK(All() == "House -Door -Roof -Lamp Tree Sky");
	CHECK(TestScene.Place(Door, House, entt::null));
	CHECK(All() == "House -Roof -Lamp -Door Tree Sky");
	CHECK(TestScene.Place(Tree, House, Lamp));
	CHECK(All() == "House -Roof -Tree -Lamp -Door Sky");

	// The links in the other direction too
	TestScene.Remove(Tree);
	TestScene.Remove(Door);
	CHECK(All() == "House -Roof -Lamp Sky");
}

TEST_CASE_FIXTURE(HierarchyFixture, "Roots change their order, also without a Transform")
{
	CHECK(TestScene.Place(Sky, entt::null, House));
	CHECK(All() == "Sky House -Door -Lamp Tree");
	CHECK(TestScene.Place(Sky, entt::null, entt::null));
	CHECK(TestScene.Place(Lamp, entt::null, Tree));
	CHECK(All() == "House -Door Lamp Tree Sky");
	CHECK_FALSE(TestScene.Place(Sky, House, Door));

	// A new one still comes last
	Add("New");
	CHECK(All() == "House -Door Lamp Tree Sky New");
}

TEST_CASE_FIXTURE(HierarchyFixture, "A place that does not exist changes nothing")
{
	CHECK_FALSE(TestScene.Place(Tree, House, Sky));   // Not a child of the house
	CHECK_FALSE(TestScene.Place(Door, House, Door));
	CHECK_FALSE(TestScene.Place(House, Door, entt::null));
	CHECK(All() == "House -Door -Lamp Tree Sky");
}

TEST_CASE_FIXTURE(HierarchyFixture, "Place() keeps the place in the world, if somebody wants it")
{
	Registry.get<Transform>(House).Position.x = 5.0f;
	Registry.get<Transform>(Tree).Position.x = 7.0f;
	CHECK(TestScene.Place(Tree, House, Door));
	CHECK(Registry.get<Transform>(Tree).Position.x == doctest::Approx(2.0f));
	CHECK(TestScene.Place(Tree, House, entt::null));
	CHECK(Registry.get<Transform>(Tree).Position.x == doctest::Approx(2.0f));
	CHECK(TestScene.Place(Tree, entt::null, House, false));
	CHECK(Registry.get<Transform>(Tree).Position.x == doctest::Approx(2.0f));
}

TEST_CASE_FIXTURE(HierarchyFixture, "A file keeps the order")
{
	TestScene.Place(Lamp, House, Door);
	TestScene.Place(Tree, entt::null, House);
	const std::string text = WriteSceneText(TestScene);
	Scene other;
	REQUIRE(ReadSceneText(text, "test", other));
	CHECK(WriteSceneText(other) == text);
	CHECK(GetName(other, other.GetRoots()[0]) == "Tree");
	CHECK(GetName(other, other.GetChildren(other.GetRoots()[1])[0]) == "Lamp");
}
```

**Continue `Tests/src/HierarchyTests.cpp`:**

```cpp
// =============================================================================
// Lines
// =============================================================================

TEST_CASE_FIXTURE(HierarchyFixture, "Only open branches have lines")
{
	CHECK(Lines() == "House Tree Sky");
	const auto lines = ListLines(TestScene, Options, Open, "");
	CHECK(lines[0].HasChildren);
	CHECK_FALSE(lines[1].HasChildren);

	OpenTo(TestScene, Lamp, Open);
	CHECK(Lines() == "House -Door -Lamp Tree Sky");
	OpenBranch(TestScene, House, Open, false);
	CHECK(Lines() == "House Tree Sky");
	OpenTo(TestScene, entt::null, Open);  // Nothing is selected
}

TEST_CASE_FIXTURE(HierarchyFixture, "A search opens what it needs")
{
	CHECK(Lines("LAMP") == "House? -Lamp");
	CHECK(Lines("ho") == "House");
	CHECK(Lines("light") == "House? -Lamp");      // The kind
	CHECK(Lines("environment") == "Sky");         // The component
	CHECK(Lines("light door") == "");             // All words
	CHECK(Lines("transform") == "");              // Everything has one, so nobody looks for it
	CHECK(Lines("  ") == "House Tree Sky");
}

TEST_CASE_FIXTURE(HierarchyFixture, "Options hide lines and sort them")
{
	All();
	Options.Order = static_cast<int>(LineOrder::Name);
	CHECK(Lines() == "House -Door -Lamp Sky Tree");
	Options.Order = static_cast<int>(LineOrder::Kind);
	CHECK(Lines() == "House -Door -Lamp Tree Sky");  // Empty, Empty, Sky

	Options = {};
	TestScene.SetEnabled(House, false);
	Registry.emplace<Transient>(Tree);
	Options.ShowDisabled = Options.ShowTransient = false;
	CHECK(Lines() == "Sky");
}

TEST_CASE_FIXTURE(HierarchyFixture, "The kind of an entity")
{
	CHECK(GetKindName(TestScene, House) == "Empty");
	CHECK(GetKindName(TestScene, Lamp) == "Light");
	CHECK(GetKindName(TestScene, Sky) == "Sky");
	Registry.emplace<CameraLens>(Tree);
	CHECK(GetKindName(TestScene, Tree) == "Camera");
	TestScene.SetActiveCamera(Tree);
	CHECK(GetKindName(TestScene, Tree) == "Active Camera");
	Registry.emplace<PostProcessing>(Door);
	CHECK(GetKind(TestScene, Door) == EntityKind::Other);
	CHECK(GetKindName(TestScene, Door) == "PostProcessing");
	CHECK(CountBelow(TestScene, House) == 2);
	Registry.remove<Name>(Door);
	CHECK(GetName(TestScene, Door) == "(no name)");
}
```

**Continue `Tests/src/HierarchyTests.cpp`:**

```cpp
// =============================================================================
// Selection
// =============================================================================

TEST_CASE_FIXTURE(HierarchyFixture, "The last one is the main one")
{
	Select(Lamp);
	Select(Tree);
	CHECK(Selected.GetMain() == Tree);
	Select(Lamp);
	CHECK(Selected.GetMain() == Lamp);
	CHECK(Selected.GetCount() == 2);

	TestScene.Remove(Lamp);
	Selected.Update(TestScene);
	CHECK(Selected.GetMain() == Tree);
	CHECK(Selected.GetCount() == 1);
}

TEST_CASE_FIXTURE(HierarchyFixture, "The selection survives a scene that is loaded again")
{
	Select(Lamp);
	const std::string text = WriteSceneText(TestScene);
	REQUIRE(ReadSceneText(text, "test", TestScene));
	Selected.Update(TestScene);
	CHECK(Selected.GetMain() != Lamp);  // Another entity
	CHECK(GetName(TestScene, Selected.GetMain()) == "Lamp");

	TestScene.Clear();
	Selected.Update(TestScene);
	CHECK(Selected.GetCount() == 0);
	CHECK(Selected.GetMain() == entt::entity(entt::null));
}

TEST_CASE_FIXTURE(HierarchyFixture, "Only the outermost entities count")
{
	Select(Tree);
	Select(Lamp);
	Select(House);
	CHECK(Selected.GetEntities(TestScene).size() == 3);
	CHECK(Selected.GetOutermost(TestScene) == std::vector{ House, Tree });
}

// =============================================================================
// Moving
// =============================================================================

TEST_CASE_FIXTURE(HierarchyFixture, "Several entities move together and stay in order")
{
	const entt::entity a = Add("A"), b = Add("B"), c = Add("C");
	CHECK(MoveEntities(TestScene, { a, b, c }, House, Lamp, true) == "");
	CHECK(All() == "House -Door -A -B -C -Lamp Tree Sky");

	// The place is one of those that move
	CHECK(MoveEntities(TestScene, { a, c }, House, a, true) == "");
	CHECK(All() == "House -Door -A -C -B -Lamp Tree Sky");
	CHECK(MoveEntities(TestScene, { b, Lamp }, House, Lamp, true) == "");
	CHECK(All() == "House -Door -A -C -B -Lamp Tree Sky");
	CHECK(MoveEntities(TestScene, { a, b }, entt::null, entt::null, true) == "");
	CHECK(All() == "House -Door -C -Lamp Tree Sky A B");
}

TEST_CASE_FIXTURE(HierarchyFixture, "All entities move, or none")
{
	const entt::entity code = Add("Code");
	Registry.emplace<Transient>(code);
	const std::string before = All();
	CHECK(MoveEntities(TestScene, { Tree, House }, Lamp, entt::null, true).find("below itself") != std::string::npos);
	CHECK(MoveEntities(TestScene, { Tree, Sky }, House, entt::null, true).find("\"Sky\" has no Transform") != std::string::npos);
	CHECK(MoveEntities(TestScene, { Tree }, Sky, entt::null, true).find("nothing can be below") != std::string::npos);
	CHECK(MoveEntities(TestScene, { Tree }, code, entt::null, true).find("made by code") != std::string::npos);
	CHECK(All() == before);
}

TEST_CASE_FIXTURE(HierarchyFixture, "Parts of a prefab stay where they are")
{
	const fs::path folder = fs::temp_directory_path() / "VizPsycheHierarchyTests";
	fs::remove_all(folder);
	const entt::entity copy = Add("Copy", House);
	const entt::entity part = Add("Part", copy);
	REQUIRE(SaveAsPrefab(TestScene, copy, Paths::ToUtf8(folder / "lamp.prefab")));

	CHECK(CheckChange(TestScene, part).find("belongs to a prefab") != std::string::npos);
	CHECK(CheckChange(TestScene, copy) == "");
	CHECK(MoveEntities(TestScene, { part }, entt::null, entt::null, true) != "");
	CHECK(MoveEntities(TestScene, { Tree }, copy, part, true).find("come first") != std::string::npos);
	CHECK_FALSE(TestScene.Place(Tree, copy, part));
	CHECK(MoveEntities(TestScene, { Tree }, copy, entt::null, true) == "");
	CHECK(MoveEntities(TestScene, { Lamp }, part, entt::null, true) == "");
	CHECK(All() == "House -Door -Copy --Part ---Lamp --Tree Sky");
	CHECK(GetKind(TestScene, copy) == EntityKind::Prefab);

	// What belongs to the scene keeps its line
	Options.ShowParts = false;
	CHECK(Lines() == "House -Door -Copy --Lamp --Tree Sky");

	// Loading gives the same order
	const std::string text = WriteSceneText(TestScene);
	REQUIRE(ReadSceneText(text, "test", TestScene));
	Options.ShowParts = true;
	CHECK(All() == "House -Door -Copy --Part ---Lamp --Tree Sky");

	Assets::Clear();
	fs::remove_all(folder);
}
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/FieldFileTests.cpp
     src/ThemeTests.cpp
     src/SceneDocumentTests.cpp
+    src/HierarchyTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

The function `Lines()` turns the whole tree into one line of text, such as `House -Door -Lamp Tree Sky`. If a test fails, you see what the user would see.

Build and run the tests now. When they pass, the difficult half is done, and we have not opened the editor once.

---

## Step 6: Icons Are Letters

In a list of 40 names, you find a lamp faster by its shape than by reading. So each line gets an icon.

We could load pictures. But then we need one for each size of the interface (**Chapter 67d**), and one for each theme. A font has solved both problems already: its letters are sharp in every size, and have the color that you give them. So we take a font whose letters are icons. ImGui can **merge** it into Roboto, and then a text can contain letters and icons side by side.

We use Font Awesome. Its free icons may be used and shipped, if the license comes with them:

```bash
# Windows (PowerShell)
curl.exe -L -o VizEngine/src/resources/editor/fonts/FontAwesome6-Solid.ttf https://github.com/FortAwesome/Font-Awesome/raw/6.7.2/webfonts/fa-solid-900.ttf
curl.exe -L -o VizEngine/src/resources/editor/fonts/FontAwesome6-LICENSE.txt https://github.com/FortAwesome/Font-Awesome/raw/6.7.2/LICENSE.txt

# Linux
curl -L -o VizEngine/src/resources/editor/fonts/FontAwesome6-Solid.ttf https://github.com/FortAwesome/Font-Awesome/raw/6.7.2/webfonts/fa-solid-900.ttf
curl -L -o VizEngine/src/resources/editor/fonts/FontAwesome6-LICENSE.txt https://github.com/FortAwesome/Font-Awesome/raw/6.7.2/LICENSE.txt
```

**Update `VizEngine/src/resources/editor/fonts/README.md`:**

```diff

 - Roboto-Medium.ttf, by Christian Robertson. Apache License 2.0, https://fonts.google.com/specimen/Roboto
 - Cousine-Regular.ttf, by Steve Matteson. Copyright (c) 2010 Google Corporation. SIL Open Font License 1.1, https://fonts.google.com/specimen/Cousine
+
+From https://github.com/FortAwesome/Font-Awesome, version 6.7.2.
+
+- FontAwesome6-Solid.ttf, by Fonticons, Inc. The file `webfonts/fa-solid-900.ttf`. SIL Open Font License 1.1, see FontAwesome6-LICENSE.txt
```

**Update `Editor/src/Appearance.cpp`:**

```diff
 		// The first font is the one that everything uses
 		if (!AddFont("Roboto-Medium.ttf"))
 			ImGui::GetIO().Fonts->AddFontDefault();
+		AddFont("FontAwesome6-Solid.ttf", true);  // Icons are letters too, see Icons.h (Chapter 69)

 		// Cousine has only Latin letters. What it does not have comes from Roboto
 		m_CodeFont = AddFont("Cousine-Regular.ttf");
```

The icons are in a part of Unicode that is reserved for private use, so they are never in the way of a real letter. We write their names once:

**Create `Editor/src/Icons.h`:**

```cpp
// Editor/src/Icons.h
// Chapter 69: Scene Hierarchy — letters of the font "Font Awesome 6 Free" that are icons.

#pragma once

// Each icon has a number in Unicode, in a range that no language uses. The bytes are this number in UTF-8.
// All of them: https://fontawesome.com/v6/search?o=r&ic=free&s=solid
namespace Editor::Icons
{
	inline constexpr const char* Bulb = "\xEF\x83\xAB";        // f0eb lightbulb
	inline constexpr const char* Camera = "\xEF\x80\xBD";      // f03d video
	inline constexpr const char* Circle = "\xEF\x86\x92";      // f192 circle-dot
	inline constexpr const char* Component = "\xEF\x84\xAE";   // f12e puzzle-piece
	inline constexpr const char* Cube = "\xEF\x86\xB2";        // f1b2 cube
	inline constexpr const char* Cubes = "\xEF\x86\xB3";       // f1b3 cubes
	inline constexpr const char* Eye = "\xEF\x81\xAE";         // f06e eye
	inline constexpr const char* EyeOff = "\xEF\x81\xB0";      // f070 eye-slash
	inline constexpr const char* Options = "\xEF\x87\x9E";     // f1de sliders
	inline constexpr const char* Sky = "\xEF\x9B\x84";         // f6c4 cloud-sun
	inline constexpr const char* Sun = "\xEF\x86\x85";         // f185 sun
}
```

If the font is missing, the log says so, and there is a question mark at the place of each icon. The editor still works.

---

## Step 7: The Panel

**Create `Editor/src/Panels/HierarchyPanel.h`:**

```cpp
// Editor/src/Panels/HierarchyPanel.h
// Chapter 69: Scene Hierarchy — the entities of the scene as a tree.

#pragma once

#include "Core/HierarchyLines.h"
#include "Core/Selection.h"
#include "Core/Theme.h"

#include <VizEngine/Core/FieldFile.h>
#include <VizEngine/Core/Scene.h>

#include <set>
#include <string>
#include <vector>

struct ImGuiMultiSelectIO;

namespace Editor
{
	struct HierarchyOptions : LineOptions
	{
		bool ShowIcons = true;
		bool ShowKind = true;
		bool ShowCount = false;
		bool ShowGuides = true;
		bool Stripes = false;
		float RowHeight = 1.3f;  // In letters

		bool Follow = true;
		bool KeepPlace = true;
	};

	class HierarchyPanel
	{
	public:
		HierarchyOptions Options;

		static constexpr const char* Name = "Hierarchy";

		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, const Theme& theme);
		void DescribeOptions(VizEngine::FieldFile& file);

	private:
		void DrawTop(VizEngine::Scene& scene, const Selection& selection);
		void DrawLines(VizEngine::Scene& scene, Selection& selection, const Theme& theme);
		void DrawLine(VizEngine::Scene& scene, Selection& selection, const Theme& theme, int index);
		void DrawSwitch(VizEngine::Scene& scene, const Selection& selection, const Theme& theme, entt::entity entity);
		void ApplyRequests(Selection& selection, const ImGuiMultiSelectIO& io) const;
		void DropOnLine(VizEngine::Scene& scene, const Selection& selection, const Theme& theme, const HierarchyLine& line);
		void DropBelowAll(VizEngine::Scene& scene, const Selection& selection, const Theme& theme, float top);
		bool Drop(VizEngine::Scene& scene, const Selection& selection, entt::entity parent, entt::entity before);

		std::vector<HierarchyLine> m_Lines;  // New in each frame
		std::set<VizEngine::UUID> m_Open;    // The branches
		char m_Search[128] = "";

		entt::entity m_Focus = entt::null;   // Its line gets the keyboard next
		bool m_ScrollToMain = false;
		std::string m_DropFault;             // Why the dragged entities cannot go where the mouse is
		std::string m_NextDropFault;
	};
}
```

`m_Open` has the branches that are open. ImGui would remember that for us, but it learns about a node only when we draw it. We have to know it before, when we make the list.

**Create `Editor/src/Panels/HierarchyPanel.cpp`:**

```cpp
// Editor/src/Panels/HierarchyPanel.cpp

#include "HierarchyPanel.h"
#include "Core/SceneEditing.h"
#include "Icons.h"

#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Prefab.h>
#include <VizEngine/Engine.h>
#include <VizEngine/GUI/Inspector.h>

#include <imgui.h>
#include <imgui_internal.h>  // FocusItem(), BeginDragDropTargetCustom()

#include <algorithm>
#include <iterator>
#include <utility>

namespace Editor
{
	using VizEngine::Scene;

	static constexpr const char* s_Payload = "Entities";  // What is dragged is always the selection

	static ImVec4 ToColor(const glm::vec3& color, float alpha = 1.0f)
	{
		return ImVec4(color.x, color.y, color.z, alpha);
	}

	static const char* GetIcon(EntityKind kind)
	{
		switch (kind)
		{
			case EntityKind::Prefab: return Icons::Cubes;
			case EntityKind::Camera: return Icons::Camera;
			case EntityKind::Sun: return Icons::Sun;
			case EntityKind::Light: return Icons::Bulb;
			case EntityKind::Sky: return Icons::Sky;
			case EntityKind::Mesh: return Icons::Cube;
			case EntityKind::Other: return Icons::Component;
			case EntityKind::Empty: break;
		}
		return Icons::Circle;
	}

	// ImGui keeps one number for each line. The entity itself is better than its place in the list, which changes
	static ImGuiSelectionUserData ToUserData(entt::entity entity)
	{
		return static_cast<ImGuiSelectionUserData>(entt::to_integral(entity));
	}

	static int FindLine(const std::vector<HierarchyLine>& lines, ImGuiSelectionUserData data)
	{
		const auto line = std::find_if(lines.begin(), lines.end(), [data](const HierarchyLine& each) { return ToUserData(each.Entity) == data; });
		return line != lines.end() ? static_cast<int>(line - lines.begin()) : -1;
	}
```

**Continue `Editor/src/Panels/HierarchyPanel.cpp`:**

```cpp
	// =========================================================================
	// The Panel
	// =========================================================================

	void HierarchyPanel::Draw(bool& isOpen, Scene& scene, Selection& selection, const Theme& theme)
	{
		if (!isOpen) return;
		if (!ImGui::Begin(Name, &isOpen))
		{
			ImGui::End();
			return;
		}
		DrawTop(scene, selection);
		m_Lines = ListLines(scene, Options, m_Open, m_Search);

		const float bottom = ImGui::GetTextLineHeightWithSpacing();
		DrawLines(scene, selection, theme);
		ImGui::SetCursorPosY(ImGui::GetWindowHeight() - ImGui::GetStyle().WindowPadding.y - bottom + ImGui::GetStyle().ItemSpacing.y);

		// The search can hide some of the selected ones, so the number is always there
		const size_t count = scene.GetRegistry().view<VizEngine::Identity>().size();
		ImGui::TextDisabled("%zu entities, %zu selected", count, selection.GetCount());
		ImGui::End();
	}

	void HierarchyPanel::DrawTop(Scene& scene, const Selection& selection)
	{
		const float button = ImGui::GetFrameHeight() + ImGui::GetStyle().ItemSpacing.x;
		ImGui::SetNextItemWidth(-button);
		const bool wasSearch = m_Search[0] != '\0';
		ImGui::InputTextWithHint("##Search", "Search name or component", m_Search, sizeof(m_Search), ImGuiInputTextFlags_EscapeClearsAll);

		// What the search has found is probably in a closed branch
		if (wasSearch && m_Search[0] == '\0' && Options.Follow)
		{
			OpenTo(scene, selection.GetMain(), m_Open);
			m_ScrollToMain = true;
		}

		ImGui::SameLine();
		if (ImGui::Button(Icons::Options, ImVec2(ImGui::GetFrameHeight(), 0.0f)))
			ImGui::OpenPopup("Options");
		ImGui::SetItemTooltip("Options, also in the preferences");
		if (ImGui::BeginPopup("Options"))
		{
			VizEngine::FieldFile fields{ std::filesystem::path() };  // Only for the names, as in Appearance::DrawTheme()
			DescribeOptions(fields);
			for (const VizEngine::ComponentField& field : fields.GetGroups()[0].Type.Fields)
			{
				ImGui::SetNextItemWidth(8.0f * ImGui::GetFontSize());
				VizEngine::DrawField(VizEngine::Engine::Get().GetUIManager(), field, field.Get(&Options));
			}
			ImGui::EndPopup();
		}
	}
```

**The options are the ones from the preferences.** `DescribeOptions()` tells a `FieldFile` about them, and the small menu asks a second, empty `FieldFile` for the same fields (**Chapter 67d**). An option that you add there appears in both places.

**After a search,** you usually want to see the entity in its place. So when the search field becomes empty, all branches above the main entity open, and the list scrolls to it.

### The list

**Continue `Editor/src/Panels/HierarchyPanel.cpp`:**

```cpp
	void HierarchyPanel::DrawLines(Scene& scene, Selection& selection, const Theme& theme)
	{
		ImGuiTableFlags flags = ImGuiTableFlags_ScrollY | ImGuiTableFlags_NoPadOuterX;
		if (Options.Stripes)
			flags |= ImGuiTableFlags_RowBg;
		if (Options.ShowKind)
			flags |= ImGuiTableFlags_Resizable;
		const ImVec2 size(0.0f, -ImGui::GetTextLineHeightWithSpacing());
		if (!ImGui::BeginTable("Entities", 3, flags, size)) return;

		ImGui::TableSetupColumn("Name", ImGuiTableColumnFlags_WidthStretch);
		ImGui::TableSetupColumn("Kind", ImGuiTableColumnFlags_WidthFixed | (Options.ShowKind ? 0 : ImGuiTableColumnFlags_Disabled),
			6.0f * ImGui::GetFontSize());
		ImGui::TableSetupColumn("On", ImGuiTableColumnFlags_WidthFixed | ImGuiTableColumnFlags_NoResize, 1.6f * ImGui::GetFontSize());

		// ImGui knows the rules for mouse and keyboard, we have the selection. Both sides only exchange requests
		const ImGuiMultiSelectIO* io = ImGui::BeginMultiSelect(ImGuiMultiSelectFlags_ClearOnEscape | ImGuiMultiSelectFlags_ClearOnClickVoid,
			static_cast<int>(selection.GetCount()), static_cast<int>(m_Lines.size()));
		ApplyRequests(selection, *io);

		const float padding = std::max(0.0f, 0.5f * (Options.RowHeight - 1.0f) * ImGui::GetFontSize());
		ImGui::PushStyleVarY(ImGuiStyleVar_FramePadding, padding);
		ImGui::PushStyleVarY(ImGuiStyleVar_CellPadding, 0.0f);
		ImGui::PushStyleVarY(ImGuiStyleVar_ItemSpacing, 0.0f);

		ImGuiListClipper clipper;
		clipper.Begin(static_cast<int>(m_Lines.size()));
		const auto include = [&](int index)
		{
			if (index >= 0)
				clipper.IncludeItemByIndex(index);
		};
		include(FindLine(m_Lines, io->RangeSrcItem));  // Shift starts from it, also if nobody sees it
		if (m_ScrollToMain)
			include(FindLine(m_Lines, ToUserData(selection.GetMain())));
		if (m_Focus != entt::null)
			include(FindLine(m_Lines, ToUserData(m_Focus)));

		m_DropFault = std::exchange(m_NextDropFault, "");
		while (clipper.Step())
		{
			for (int i = clipper.DisplayStart; i < clipper.DisplayEnd; i++)
				DrawLine(scene, selection, theme, i);
		}
		m_ScrollToMain = false;
		ImGui::PopStyleVar(3);

		ApplyRequests(selection, *ImGui::EndMultiSelect());

		// Near an edge, a dragged entity moves the list
		const ImGuiPayload* payload = ImGui::GetDragDropPayload();
		if (payload && payload->IsDataType(s_Payload))
		{
			const float edge = 2.0f * ImGui::GetFontSize();
			const float top = ImGui::GetMousePos().y - ImGui::GetWindowPos().y;
			const float bottom = ImGui::GetWindowHeight() - top;
			const float step = 20.0f * ImGui::GetFontSize() * ImGui::GetIO().DeltaTime;
			if (top < edge)
				ImGui::SetScrollY(std::max(0.0f, ImGui::GetScrollY() - step));
			else if (bottom < edge)
				ImGui::SetScrollY(std::min(ImGui::GetScrollMaxY(), ImGui::GetScrollY() + step));
		}
		const float end = ImGui::GetCurrentTable()->RowPosY2;  // Of the last line
		ImGui::EndTable();
		DropBelowAll(scene, selection, theme, end);
	}
```

**The clipper** asks only for the lines that fit into the panel (**Chapter 67b**). But some have to be there although nobody sees them. Shift + click starts from the line of the last click. If you have scrolled away from it, ImGui still has to meet it, or it would not know in which direction to select.

**Three columns**: the name takes what is left, the kind can be made wider with the mouse, and the switch is as wide as its icon.

**Continue `Editor/src/Panels/HierarchyPanel.cpp`:**

```cpp
	void HierarchyPanel::ApplyRequests(Selection& selection, const ImGuiMultiSelectIO& io) const
	{
		for (const ImGuiSelectionRequest& request : io.Requests)
		{
			if (request.Type == ImGuiSelectionRequestType_SetAll)
			{
				selection.Clear();
				for (const HierarchyLine& line : m_Lines)
				{
					if (request.Selected && line.IsMatch)
						selection.Add(line.ID);
				}
				continue;
			}

			// The one that was clicked comes last, so that it becomes the main one
			int first = FindLine(m_Lines, request.RangeFirstItem);
			int last = FindLine(m_Lines, request.RangeLastItem);
			if (first < 0 || last < 0) continue;
			const int step = request.RangeDirection < 0 ? -1 : 1;
			if (step < 0)
				std::swap(first, last);
			for (int i = first; i != last + step; i += step)
			{
				if (request.Selected)
					selection.Add(m_Lines[i].ID);
				else
					selection.Remove(m_Lines[i].ID);
			}
		}
	}
```

`RangeDirection` is a small thing that you would miss. If you click on line 9 and then with Shift on line 4, the request says "4 to 9". But you have clicked on 4 last, so 4 has to be the main one, and we go backwards.

### One line

**Continue `Editor/src/Panels/HierarchyPanel.cpp`:**

```cpp
	// =========================================================================
	// One Line
	// =========================================================================

	void HierarchyPanel::DrawLine(Scene& scene, Selection& selection, const Theme& theme, int index)
	{
		const HierarchyLine line = m_Lines[index];
		const entt::registry& registry = scene.GetRegistry();
		ImGui::PushID(static_cast<int>(entt::to_integral(line.Entity)));
		ImGui::TableNextRow();
		ImGui::TableNextColumn();

		const float left = ImGui::GetCursorScreenPos().x;
		const float indent = ImGui::GetStyle().IndentSpacing;
		ImGui::SetCursorPosX(ImGui::GetCursorPosX() + line.Depth * indent);

		// The node has no text, because the icon has another color than the name
		ImGuiTreeNodeFlags flags = ImGuiTreeNodeFlags_OpenOnArrow | ImGuiTreeNodeFlags_OpenOnDoubleClick | ImGuiTreeNodeFlags_NoTreePushOnOpen
			| ImGuiTreeNodeFlags_SpanAllColumns | ImGuiTreeNodeFlags_AllowOverlap | ImGuiTreeNodeFlags_FramePadding;
		if (!line.HasChildren)
			flags |= ImGuiTreeNodeFlags_Leaf;
		if (selection.Contains(line.ID))
			flags |= ImGuiTreeNodeFlags_Selected;
		ImGui::SetNextItemOpen(line.IsOpen);
		ImGui::SetNextItemSelectionUserData(ToUserData(line.Entity));
		ImGui::TreeNodeEx("##Line", flags);

		// A search opens its branches itself
		if (ImGui::IsItemToggledOpen() && m_Search[0] == '\0')
		{
			if (ImGui::GetIO().KeyAlt)
				OpenBranch(scene, line.Entity, m_Open, !line.IsOpen);
			else if (line.IsOpen)
				m_Open.erase(line.ID);
			else
				m_Open.insert(line.ID);
		}

		// ImGui closes a branch with the left arrow. If there is nothing to close, we go to the parent
		if (ImGui::IsItemFocused() && ImGui::IsKeyPressed(ImGuiKey_LeftArrow) && !(line.IsOpen && line.HasChildren))
		{
			const auto parent = std::find_if(std::make_reverse_iterator(m_Lines.begin() + index), m_Lines.rend(),
				[&line](const HierarchyLine& other) { return other.Depth < line.Depth; });
			if (parent != m_Lines.rend())
			{
				m_Focus = parent->Entity;
				selection.Clear();
				selection.Add(parent->ID);
			}
		}
		if (m_Focus == line.Entity)
		{
			ImGui::FocusItem();
			m_Focus = entt::null;
		}
		if (m_ScrollToMain && line.Entity == selection.GetMain())
			ImGui::SetScrollHereY();

		if (ImGui::BeginDragDropSource())
		{
			ImGui::SetDragDropPayload(s_Payload, nullptr, 0);
			if (selection.GetCount() > 1)
				ImGui::Text("%zu entities", selection.GetCount());
			else
				ImGui::TextUnformatted(GetName(scene, line.Entity).c_str());
			if (!m_DropFault.empty())
			{
				ImGui::PushTextWrapPos(20.0f * ImGui::GetFontSize());
				ImGui::TextColored(ToColor(theme.Error), "%s", m_DropFault.c_str());
				ImGui::PopTextWrapPos();
			}
			ImGui::EndDragDropSource();
		}
		DropOnLine(scene, selection, theme, line);

		if (Options.ShowGuides)
		{
			const float top = ImGui::GetItemRectMin().y;
			const float bottom = ImGui::GetItemRectMax().y;
			for (int depth = 0; depth < line.Depth; depth++)
			{
				const float x = left + depth * indent + ImGui::GetStyle().FramePadding.x + 0.5f * ImGui::GetFontSize();
				ImGui::GetWindowDrawList()->AddLine(ImVec2(x, top), ImVec2(x, bottom), ImGui::GetColorU32(ImGuiCol_TreeLines));
			}
		}

		// What the scene does not own has the color of the accent, what does nothing is dim
		glm::vec3 color = theme.Text;
		if (registry.all_of<VizEngine::PrefabCopy>(line.Entity))
			color = theme.Accent;
		else if (registry.all_of<VizEngine::PrefabPart>(line.Entity))
			color = glm::mix(theme.Text, theme.Accent, 0.6f);
		if (!line.IsMatch || !scene.IsActive(line.Entity))
			color = theme.DimText;
		if (VizEngine::IsPrefabMissing(scene, line.Entity))
			color = theme.Error;

		if (Options.ShowIcons)
		{
			// The icons are not equally wide, but the names begin at the same place
			const char* icon = GetIcon(GetKind(scene, line.Entity));
			const float width = 1.5f * ImGui::GetFontSize();
			ImGui::SameLine(0.0f, 0.0f);
			const ImVec2 place = ImGui::GetCursorScreenPos();
			ImGui::GetWindowDrawList()->AddText(
				ImVec2(place.x + 0.5f * (width - ImGui::CalcTextSize(icon).x), place.y + ImGui::GetStyle().FramePadding.y),
				ImGui::GetColorU32(ToColor(color, 0.8f)), icon);
			ImGui::Dummy(ImVec2(width, 0.0f));
		}
		ImGui::SameLine(0.0f, Options.ShowIcons ? 0.3f * ImGui::GetFontSize() : 0.0f);
		ImGui::PushStyleColor(ImGuiCol_Text, ToColor(color));
		ImGui::TextUnformatted(GetName(scene, line.Entity).c_str());
		ImGui::PopStyleColor();
		if (Options.ShowCount && line.HasChildren)
		{
			ImGui::SameLine();
			ImGui::TextDisabled("%d", CountBelow(scene, line.Entity));
		}

		if (ImGui::TableNextColumn())
		{
			ImGui::AlignTextToFramePadding();
			ImGui::TextDisabled("%s", GetKindName(scene, line.Entity).c_str());
		}
		ImGui::TableNextColumn();
		DrawSwitch(scene, selection, theme, line.Entity);
		ImGui::PopID();
	}
```

**`NoTreePushOnOpen`** is the flag that makes a list out of a tree. Usually, ImGui remembers for each open node that the following ones are inside, and waits for a `TreePop()`. With a clipper, the parent of a visible line may not have been drawn at all. So we do the indentation ourselves. This has a price: ImGui no longer knows which line is the parent, and the left arrow does not go there. We look for it in our list: it is the next line above that has less depth.

**The guides**, the thin lines from a parent to its children, work the same way. Each line draws a short piece for each level above it. Together they look like long lines, and it does not matter whether their beginning is visible.

**Continue `Editor/src/Panels/HierarchyPanel.cpp`:**

```cpp
	void HierarchyPanel::DrawSwitch(Scene& scene, const Selection& selection, const Theme& theme, entt::entity entity)
	{
		const bool isOn = scene.IsEnabled(entity);
		const std::string fault = CheckChange(scene, entity);

		// The arrow keys should stay in the tree
		ImGui::PushItemFlag(ImGuiItemFlags_NoNav, true);
		const bool isPressed = ImGui::InvisibleButton("Switch", ImVec2(1.6f * ImGui::GetFontSize(), ImGui::GetFrameHeight()));
		ImGui::PopItemFlag();
		const bool isHovered = ImGui::IsItemHovered();
		ImGui::SetItemTooltip("%s", !fault.empty() ? fault.c_str() : isOn ? "Switch off, with everything below" : "Switch on");

		const char* icon = isOn ? Icons::Eye : Icons::EyeOff;
		const ImVec2 min = ImGui::GetItemRectMin();
		const ImVec2 max = ImGui::GetItemRectMax();
		const ImVec2 size = ImGui::CalcTextSize(icon);
		const float alpha = !fault.empty() ? 0.3f : isHovered || !isOn ? 1.0f : 0.6f;
		ImGui::GetWindowDrawList()->AddText(ImVec2(0.5f * (min.x + max.x - size.x), 0.5f * (min.y + max.y - size.y)),
			ImGui::GetColorU32(ToColor(isHovered && fault.empty() ? theme.Text : theme.DimText, alpha)), icon);

		if (!isPressed || !fault.empty()) return;

		// One of the selected lines switches all of them, except for the parts of prefabs
		if (!selection.Contains(scene.GetID(entity)))
		{
			scene.SetEnabled(entity, !isOn);
			return;
		}
		for (entt::entity each : selection.GetEntities(scene))
		{
			if (CheckChange(scene, each).empty())
				scene.SetEnabled(each, !isOn);
		}
	}
```

The eye is `Scene::SetEnabled()`. It is not "hide it in the editor for a moment": the entity is off, in the game too, and the scene has changed.

If the line is one of several selected ones, all of them are switched. This is a rule that people expect everywhere. What you do to one of the selected things, you do to all.

### Dragging

**Continue `Editor/src/Panels/HierarchyPanel.cpp`:**

```cpp
	// =========================================================================
	// Dragging
	// =========================================================================

	static entt::entity GetNextSibling(const Scene& scene, entt::entity entity)
	{
		const entt::entity parent = scene.GetParent(entity);
		const std::vector<entt::entity> siblings = parent != entt::null ? scene.GetChildren(parent) : scene.GetRoots();
		const auto place = std::find(siblings.begin(), siblings.end(), entity);
		return place != siblings.end() && place + 1 != siblings.end() ? *(place + 1) : entt::null;
	}

	void HierarchyPanel::DropOnLine(Scene& scene, const Selection& selection, const Theme& theme, const HierarchyLine& line)
	{
		const ImVec2 min = ImGui::GetItemRectMin();
		const ImVec2 max = ImGui::GetItemRectMax();
		if (!ImGui::BeginDragDropTarget()) return;

		// The upper and the lower quarter mean between two lines. That only makes sense if the lines show the order of the scene
		const float part = (ImGui::GetMousePos().y - min.y) / (max.y - min.y);
		const bool canOrder = Options.Order == static_cast<int>(LineOrder::Scene) && m_Search[0] == '\0';
		const bool isAbove = canOrder && part < 0.25f;
		const bool isBelow = canOrder && part > 0.75f;

		entt::entity parent = line.Entity;
		entt::entity before = entt::null;
		if (isAbove)
		{
			parent = scene.GetParent(line.Entity);
			before = line.Entity;
		}
		else if (isBelow && line.IsOpen && line.HasChildren)
			before = scene.GetChildren(line.Entity).front();  // The next line is its first child
		else if (isBelow)
		{
			parent = scene.GetParent(line.Entity);
			before = GetNextSibling(scene, line.Entity);
		}

		if (Drop(scene, selection, parent, before))
		{
			const ImU32 color = ImGui::GetColorU32(ToColor(m_NextDropFault.empty() ? theme.Accent : theme.Error));
			ImDrawList* list = ImGui::GetWindowDrawList();
			ImGui::TablePushBackgroundChannel();  // Across all columns
			if (isAbove || isBelow)
			{
				const float y = isAbove ? min.y : max.y;
				list->AddLine(ImVec2(min.x, y), ImVec2(max.x, y), color, 2.0f);
			}
			else
				list->AddRect(min, max, color, 0.0f, 0, 2.0f);
			ImGui::TablePopBackgroundChannel();
		}
		ImGui::EndDragDropTarget();
	}

	// The empty space under the last line: no parent, and the last place
	void HierarchyPanel::DropBelowAll(Scene& scene, const Selection& selection, const Theme& theme, float top)
	{
		const ImRect rest(ImVec2(ImGui::GetItemRectMin().x, top), ImGui::GetItemRectMax());  // The last item is the whole table
		if (rest.GetHeight() <= 0.0f || !ImGui::BeginDragDropTargetCustom(rest, ImGui::GetID("Rest"))) return;
		if (Drop(scene, selection, entt::null, entt::null))
		{
			ImGui::GetWindowDrawList()->AddLine(rest.Min, ImVec2(rest.Max.x, rest.Min.y),
				ImGui::GetColorU32(ToColor(m_NextDropFault.empty() ? theme.Accent : theme.Error)), 2.0f);
		}
		ImGui::EndDragDropTarget();
	}

	// True as long as the entities are over this place
	bool HierarchyPanel::Drop(Scene& scene, const Selection& selection, entt::entity parent, entt::entity before)
	{
		const ImGuiPayload* payload = ImGui::AcceptDragDropPayload(s_Payload,
			ImGuiDragDropFlags_AcceptBeforeDelivery | ImGuiDragDropFlags_AcceptNoDrawDefaultRect);
		if (!payload) return false;

		const std::vector<entt::entity> entities = selection.GetOutermost(scene);
		m_NextDropFault = CheckMove(scene, entities, parent, before);
		if (payload->IsDelivery() && m_NextDropFault.empty())
		{
			MoveEntities(scene, entities, parent, before, Options.KeepPlace);
			if (parent != entt::null && Options.Follow)
				m_Open.insert(scene.GetID(parent));
		}
		return true;
	}
```

A line is a target with three parts. In the middle, you drop *onto* the entity, and it becomes the parent. In the upper and lower quarter, you drop *between* two lines.

That there is a "between" depends on the list again. If the lines are sorted by name, the place between two of them means nothing for the scene. So then, and during a search, the whole line is the middle.

**Nothing is in the payload.** ImGui could carry the dragged data for us. But what is dragged is always the selection, and we have it.

`ImGuiDragDropFlags_AcceptBeforeDelivery` lets us look at the entities while they are still in the air. So the marker is red, and the reason is at the mouse, *before* you let go.

Last, the options:

**Continue `Editor/src/Panels/HierarchyPanel.cpp`:**

```cpp
	void HierarchyPanel::DescribeOptions(VizEngine::FieldFile& file)
	{
		file.AddGroup("Hierarchy", Options)
			.Choice("Order", &HierarchyOptions::Order, { "Scene", "Name", "Kind" }).Help("Only of the lines. Dropping between two of them works in the order of the scene")
			.Field("Icons", &HierarchyOptions::ShowIcons)
			.Field("Kind", &HierarchyOptions::ShowKind).Help("A column that says what the entity is")
			.Field("Number Below", &HierarchyOptions::ShowCount).Help("How many entities are in the branch")
			.Field("Guides", &HierarchyOptions::ShowGuides).Help("Lines from a parent down to its last child")
			.Field("Stripes", &HierarchyOptions::Stripes)
			.Field("Row Height", &HierarchyOptions::RowHeight, { 1.0f, 2.5f })
			.Field("Parts of Prefabs", &HierarchyOptions::ShowParts)
			.Field("Switched Off", &HierarchyOptions::ShowDisabled)
			.Field("Made by Code", &HierarchyOptions::ShowTransient).Help("Entities that no scene file contains")
			.Field("Follow", &HierarchyOptions::Follow).Help("Open branches after a search or a drop, so that the selected entity is visible")
			.Field("Keep Place", &HierarchyOptions::KeepPlace).Help("A dropped entity stays where it is in the world. Otherwise its numbers stay, and it moves");
	}
}
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/SceneFiles.h
     src/Commands.cpp
     src/Commands.h
+    src/Icons.h
+    src/Panels/HierarchyPanel.cpp
+    src/Panels/HierarchyPanel.h
     src/Panels/ViewportPanel.cpp
     src/Panels/ViewportPanel.h
     src/Panels/ConsolePanel.cpp
```

---

## Step 8: Into the Editor

A panel needs a place in the file of a layout (**Chapter 67d**):

**Update `Editor/src/Core/Layout.h`:**

```diff
 	{
 		bool Viewport = true;
 		bool Console = true;
+		bool Hierarchy = true;  // Chapter 69
 	};

 	struct Layout
```

**Update `Editor/src/Core/Layout.cpp`:**

```diff
 		return file.AddGroup("Panels", open)
 			.NotInInspector()  // The menu does it
 			.Field("Viewport", &OpenPanels::Viewport)
-			.Field("Console", &OpenPanels::Console);
+			.Field("Console", &OpenPanels::Console)
+			.Field("Hierarchy", &OpenPanels::Hierarchy);
 	}

 	static void DescribeLayout(VizEngine::FieldFile& file, Layout& layout)
...
 	bool ReadLayout(const std::filesystem::path& file, Layout& layout)
 	{
 		Layout read;
-		read.Open = { false, false };
+		read.Open = { false, false, false };
 		VizEngine::FieldFile fields(file);
 		DescribeLayout(fields, read);
 		if (!fields.Read() || read.Places.empty()) return false;
```

The outline exists since **Chapter 32**, and each view can have its own selected object (**Chapter 67**). So the viewport only has to pass it on:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 		void Create();
 		void OnSceneLoaded(VizEngine::Scene& scene, const std::string& path);

-		/** Before the picture: move the camera and give it to the view. */
-		void Update();
+		/** Before the picture: move the camera and give it to the view. The selected entity gets the outline (Chapter 69). */
+		void Update(entt::entity selected);

 		/** The panel itself. It also notes how large the next picture has to be. */
 		void Draw(bool& isOpen);
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 		m_Camera.MoveTo(scene.GetCamera(entity, 1.0f), lens->NearPlane, lens->FarPlane);
 	}

-	void ViewportPanel::Update()
+	void ViewportPanel::Update(entt::entity selected)
 	{
+		m_View->SelectedObject = selected;
+
 		// Not the time of the game, which can stand still (Chapter 63)
 		m_Camera.Update(ReadInput(), Engine::Get().GetClock().GetUnscaledDelta());

```

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Core/Layout.h"
 #include "Core/LogHistory.h"
 #include "Core/RenderingOptions.h"
+#include "Core/Selection.h"
 #include "Layouts.h"
 #include "Panels/ConsolePanel.h"
+#include "Panels/HierarchyPanel.h"
 #include "Panels/PreferencesPanel.h"
 #include "Panels/ViewportPanel.h"
 #include "SceneFiles.h"
...
 		SceneFiles m_SceneFiles;  // Chapter 67e
 		bool m_IsSameScene = false;  // It comes again after a new build of the game (Chapter 67f)

+		// Chapter 69. All panels share the selection
+		Selection m_Selection;
+		HierarchyPanel m_Hierarchy;
+
 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
 		bool m_ResetLayout = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		IMGUI_CHECKVERSION();

 		// Only here. The Sandbox and the games keep their panels as they are
-		ImGui::GetIO().ConfigFlags |= ImGuiConfigFlags_DockingEnable;
+		// Arrow keys move through lists and trees (Chapter 69)
+		ImGui::GetIO().ConfigFlags |= ImGuiConfigFlags_DockingEnable | ImGuiConfigFlags_NavEnableKeyboard;

 		// The scene stays as it is in the file: no behaviour starts, no system of the game runs (Chapter 65)
 		auto& runtime = Engine::Get().GetSceneRuntime();
...
 		// Lights and cameras have no mesh (Chapter 61). The long name, because the game may have a system "Shapes"
 		runtime.AddSystem("Editor: Shapes", VizEngine::Phase::LateUpdate, [this](VizEngine::Scene& scene, float)
 		{
-			if (m_Viewport.Options.ShowShapes)
-				VizEngine::DrawEntityShapes(scene, entt::null, true, 16.0f / 9.0f, &Engine::Get().GetSceneRenderer(), true);
+			// The selected one always, the others only if somebody wants to see them (Chapter 69)
+			VizEngine::DrawEntityShapes(scene, m_Selection.GetMain(), m_Viewport.Options.ShowShapes, 16.0f / 9.0f,
+				&Engine::Get().GetSceneRenderer(), true);
 		}, VizEngine::RunWhenStopped);

 		m_Viewport.Create();
...
 			if (!fault.empty())
 				m_SceneFiles.ShowMessage(fault);
 		} });
+		addSwitch("Window", HierarchyPanel::Name, "", m_Open.Hierarchy);
 		addSwitch("Window", ViewportPanel::Name, "", m_Open.Viewport);
 		addSwitch("Window", ConsolePanel::Name, "", m_Open.Console);
 		m_Commands.push_back({ "Window", "Reset Layout", "", [this] { m_ResetLayout = true; } });
...
 	{
 		m_Appearance.DescribeOptions(m_File);
 		m_Preferences.AddPart("Appearance", "Appearance Theme Colors", [this] { m_Appearance.DrawTheme(); });
+		m_Hierarchy.DescribeOptions(m_File);
 		m_Viewport.DescribeOptions(m_File);
 		m_Rendering.Read({});  // The values before Load() are the defaults
 		m_Rendering.Describe(m_File);
...
 		if (!m_IsSameScene)
 			m_Viewport.OnSceneLoaded(scene, Engine::Get().GetSceneRuntime().GetScenePath());
 		m_SceneFiles.OnSceneLoaded();
+		m_Selection.Update(scene);  // The entities are new, also if it is the same scene (Chapter 69)
 	}

 	std::string EditorApp::KeepScene()
...
 	void EditorApp::OnUpdate(float)
 	{
 		m_IsSameScene = false;
-		m_Viewport.Update();
+		m_Selection.Update(Engine::Get().GetSceneRuntime().GetScene());
+		m_Viewport.Update(m_Selection.GetMain());
 	}

 	void EditorApp::OnEvent(VizEngine::Event& event)
...
 		if (!m_Preferences.IsWaitingForKey() && !VizEngine::Input::IsCursorCaptured() && !ImGui::GetTopMostPopupModal())
 			RunShortcuts(m_Commands);
 		PlacePanels();
+		m_Hierarchy.Draw(m_Open.Hierarchy, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme());
 		m_Viewport.Draw(m_Open.Viewport);
 		m_Console.Draw(m_Open.Console, m_Appearance);

...
 			ImGui::DockBuilderRemoveNode(space);
 			ImGui::DockBuilderAddNode(space, ImGuiDockNodeFlags_DockSpace);
 			ImGui::DockBuilderSetNodeSize(space, ImGui::GetMainViewport()->WorkSize);
-			ImGuiID bottom = 0, rest = 0;
+			ImGuiID bottom = 0, left = 0, rest = 0;
 			ImGui::DockBuilderSplitNode(space, ImGuiDir_Down, 0.25f, &bottom, &rest);
+			ImGui::DockBuilderSplitNode(rest, ImGuiDir_Left, 0.25f, &left, &rest);
+			ImGui::DockBuilderDockWindow(HierarchyPanel::Name, left);
 			ImGui::DockBuilderDockWindow(ViewportPanel::Name, rest);
 			ImGui::DockBuilderDockWindow(ConsolePanel::Name, bottom);
 			ImGui::DockBuilderFinish(space);
 		}
+		else if (!ImGui::FindWindowSettingsByID(ImHashStr(HierarchyPanel::Name)))
+		{
+			// The layout is older than the panel. It gets a place next to the viewport (Chapter 69)
+			const ImGuiWindowSettings* viewport = ImGui::FindWindowSettingsByID(ImHashStr(ViewportPanel::Name));
+			if (const ImGuiDockNode* node = viewport ? ImGui::DockBuilderGetNode(viewport->DockId) : nullptr)
+			{
+				ImGui::DockBuilderSetNodeSize(node->ID, node->SizeRef);  // The one in the file. It has no other before the first frame
+				ImGuiID left = 0, rest = 0;
+				ImGui::DockBuilderSplitNode(viewport->DockId, ImGuiDir_Left, 0.25f, &left, &rest);
+				ImGui::DockBuilderDockWindow(HierarchyPanel::Name, left);
+				ImGui::DockBuilderFinish(space);
+			}
+		}
 		ImGui::DockSpaceOverViewport(space);
 	}
 }
```

**`Update()` twice.** Once per frame, and once after loading. Between these two moments, the main entity would be a handle from a scene that is gone.

**Lights and cameras** have no mesh and so no outline. `DrawEntityShapes()` takes the selected entity since **Chapter 61**, and shows its range, its view or its axes. Now this also works if **View > Lights and Cameras** is off: then you see only the shape of the selected one.

**An old layout does not know the panel.** You have used the editor before, so there is a file with the places of your panels, and the hierarchy is not in it. ImGui would open it as a loose window in the middle. So we look for its entry, and if there is none, the viewport gives a quarter of its width. Before the first frame, the dock nodes from the file have no size yet, only the one that they had, `SizeRef`. Without the line that sets it, the new panel would be six pixels wide.

---

## Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure
build\bin\Debug\Editor.exe

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
./build/bin/Editor
```

### Check it

Nothing here is saved unless you press Ctrl+S.

1. **Look around.** The hierarchy is at the left. Click on **Glass Pane**, and it has an outline in the viewport. Use the arrow keys. Open **Lamp Pivot** with the right arrow, go down to **Lamp**, and press the left arrow: you are at its parent again.
2. **Several.** Click on **Duck**, then with Shift on **Glass Pane**, then with Ctrl on **Water Bottle** and on **Light 1**:

   ![The tree with four selected lines: Duck, Sphere, Glass Pane and Light 1. Below the tree: 161 entities, 4 selected](../images/69-several.png)

   Water Bottle was in the range, and Ctrl has taken it out. Escape clears everything.
3. **Search.** Type `light`:

   ![The search text light. The tree shows the sun, four lights and a lamp. The name of its parent, Lamp Pivot, is dim](../images/69-search.png)

   The sun is there, because it has a component `DirectionalLight`. Lamp Pivot is dim: it does not match, but it shows where the lamp is. Click on **Lamp**, and delete the search text. The tree shows you the lamp in its place.
4. **Order.** Drag the duck slowly over **Sea**. Near its edges, a line shows that the duck will be between two others. In the middle, there is a frame around **Sea**:

   | Between | Onto |
   |---|---|
   | ![The duck is dragged. A line is between Ground and Sea](../images/69-between.png) | ![The duck is dragged. A frame is around Sea](../images/69-onto.png) |

   Drop it onto **Sea**. The duck does not move in the world, and the name of the scene has a star now. Drag it back to the empty space below the last line.
5. **Refused.** Drag **Lamp** out of **Lamp Pivot**:

   ![The marker is red. At the mouse: Lamp belongs to a prefab. A scene does not save changes of the parts of a copy](../images/69-refused.png)

6. **The switch.** Click on the eye of **Lamp Pivot**. The lamp goes dark, and its line is dim too, because its parent is off.
7. **Options.** The button next to the search opens them:

   ![The options over the viewport. The tree is sorted by kind, has stripes, higher lines, and the number of entities below each branch](../images/69-options.png)

   Here, **Order** is on **Kind**, and **Number Below** and **Stripes** are on. All of them are in the preferences too.
8. **A new build.** If you have a game that is a library, such as DuckDuckRun (**Chapter 66f**), open it in the editor. Select something, change a number in its code, and build it. The scene comes back, and the same entity is still selected.

---

## What Does It Cost?

Measured on Linux with a Ryzen 9 7950X3D, in a release build. The scene has 100 roots with 59 children each:

| 6000 entities | Per frame |
|---|---|
| Make the list, all branches closed | 0.07 ms |
| All open, in the order of the scene | 0.29 ms |
| All open, by name | 0.67 ms |
| All open, by kind | 0.92 ms |
| A search that finds 1500 lines | 0.98 ms |
| `Selection::Update()` with 5900 selected | 0.89 ms |

The street has less than a tenth of that. So making a new list each time is the right decision for our scenes. If we ever have 100,000 entities, it will be the wrong one.

---

## Limits of the Method

- **You cannot create, rename or delete anything yet.**
- **No undo.** A wrong drop has to be dragged back. If you do not remember from where, open the scene again without saving.
- **The picture shows only the main entity**, even if many are selected. The root of a model, such as **Flower Vase**, has no mesh of its own, so it has only axes.
- **A click in the picture selects nothing.**
- **The parts of a prefab cannot change.** The scene would lose it, so the editor refuses.
- **Dragging out of a rotated and stretched parent** can change the shape of an object, because position, rotation and scale cannot describe every matrix (**Chapter 53**).
- **Open branches are forgotten** when the editor closes.
- **The search knows only the letters A to Z** as both small and capital. It does not find `Übergang` if you type `übergang`.
- **Not tried:** Visual Studio and a real Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Question marks in place of the icons | The font is missing, or it was not merged into the first font | Look at the log. `AddFont()` for the icons has to come right after Roboto |
| The arrow keys do nothing | Navigation is off by default | `ImGuiConfigFlags_NavEnableKeyboard` |
| Shift selects too much, or nothing | The user data is the index of the line, and the list has changed | Use the entity, and look for its line |
| Shift works only while the first line is visible | The clipper leaves it out | `IncludeItemByIndex()` with `RangeSrcItem` |
| Only the name can be clicked | The node ends with its text | `SpanAllColumns`, and `AllowOverlap` for the switch |
| Dropping below the last line does nothing | Inside a table, the mouse has to be in the current column | Do it after `EndTable()`, as `DropBelowAll()` does |
| The new panel is a thin line at the left | The dock node has no size before the first frame | `DockBuilderSetNodeSize()` with `SizeRef` |
| The order is another one after loading | An entity of the scene was before a part of a prefab | `Place()` has to refuse it |

---

## Milestone

**Chapter 69 Complete — Scene Hierarchy**

At this point, your engine has:

**A tree of the scene** that is always right, because nobody has to update it.

**A selection** that knows IDs, and survives a new build of the game.

**An order** that you decide, for children and for roots.

**A reason at the mouse** when something cannot be dropped.

**Icons**, for this panel and for all others.

---

## Exercises

1. **Leave something out.** In the console, `-word` hides the lines with this word. Teach it to the search of the hierarchy. *Check:* `light -sun` finds the four lights and the lamp, but not the sun. Write a test in `HierarchyTests.cpp` for it.
2. **Close everything.** After a while, too many branches are open. Add a command **View > Close All Branches**. *Check:* open two houses, select a window in one of them, and run the command. The tree is as short as after the start, and the window is still selected.
3. **Remember the branches.** The camera of the editor returns to its old place in each scene, because `ViewportPanel` keeps it in a file (**Chapter 67c**). Do the same with the open branches. A `FieldFile` can keep a text, and an ID can become one. *Check:* open a branch, close the editor, and start it again. The branch is open. In another scene, it is not.

---

## What's Next

You can see everything now, and put it in order. But the scene still contains only what somebody has written into its file.

**Chapter 69b: Editing Entities** lets you create, rename, duplicate and delete entities, and copy them from one scene into another one.

> **Next:** [Chapter 69b: Editing Entities](69b_EditingEntities.md)

> **Previous:** [Chapter 68: Installed Engine](68_InstalledEngine.md)

> **Index:** [Table of Contents](INDEX.md)
