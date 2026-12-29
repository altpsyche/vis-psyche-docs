\newpage

# Chapter 72g: Materials

A click on a material in the asset browser shows its values in the inspector, with a ball that you can turn. Nobody in the scene has to use it. Fields and lists show pictures of assets, and any material can become a file.

---

## Introduction

Look at `gold.material` in the browser. You see a gold ball, and you want it less shiny. Now try to change it.

You cannot. Since **Chapter 70c**, the inspector shows the values of a material, but only below an entity that uses it. In the street, nobody uses the gold. So you make a cube, give it the gold, change the value, save, and delete the cube again. And you judge the gold on a cube in the dark, because the street is dark.

The other way does not work either. You like the metal of the street lamp, and you want it for a fence. It is inside a glTF file, and the inspector shows it in gray.

Choosing is hard too. The list of a texture field shows a lot of names, and you have to know which one is the brick that you have in mind.

**This chapter's solution** shows a material without an entity. The inspector has everything we need for that already: all kinds of fields, several objects at once, undo, dragging. It just asks for entities. So we give it some, in a scene that nobody sees.

The idea to keep from this chapter:

> **A value belongs to a file, not to the object that you found it on.**

---

## What We're Building

![The editor with the street. The material facade_brick is selected in the asset browser. The inspector shows its name, its path, the number of its users, three buttons, a large ball with bricks, and the values below](../images/72g-inspector.png)

| Class / File | Description |
|---|---|
| **AssetPicture** | Draws the picture of an asset, anywhere in the editor. |
| **Picker** and **FieldWidgets** update | Pictures in lists and fields. |
| **MaterialEditing** update | `ChosenMaterials`: materials without an entity of the scene. `SaveMaterialAs()`: a new file from a material. |
| **AssetPanel** update | Tells which materials somebody has clicked. |
| **InspectorPanel** update | Shows material files, a preview, and a question for the new file. |
| **Studio** update | Other shapes than a ball. |

---

## Background

### Where do you edit a file?

Editors have found two places for this:

| | In the inspector | In a window of its own |
|---|---|---|
| Used by | Unity, Godot | Unreal Engine |
| You click | Once | Twice |
| Several files at once | Yes, the same value for all | One window for each file |
| The entity you were working on | Goes away, until you click it again | Stays visible |

Unreal Engine needs the window because its materials are graphs with many boxes. Ours is a list of values, and a list of values is what the inspector is made for. For the last line of the table, we have the lock since **Chapter 70**.

### What was clicked last?

There are now two selections: entities in the hierarchy, and files in the browser. The inspector shows the one that was clicked last. This sounds simple, but look at these cases:

1. You click the brick, then a house, then the brick again. The browser does not get a new selection the third time, because the brick was still selected there.
2. You change the brick and press Ctrl+Z. Undo also brings back the selection of the entities (**Chapter 70e**). But you have not clicked on any, and the inspector should stay with the brick.
3. You select a house, and drag a texture from the browser into a field of the inspector. If the beginning of the drag counted as a click, the field would be gone before you reach it.

So comparing selections is not enough. The browser has to report the click itself, and the selection of entities has to say if somebody has touched it.

---

## Step 1: Pictures Everywhere

The asset browser draws pictures since **Chapter 72b**. We take this code out of it, so that others can use it too:

**Create `Editor/src/Panels/AssetPicture.h`:**

```cpp
// Editor/src/Panels/AssetPicture.h
// Chapter 72g: Materials — the picture of an asset outside of the asset browser.

#pragma once

#include "Core/AssetList.h"

#include <functional>
#include <string>

struct ImVec2;
namespace VizEngine { class Texture; }

namespace Editor
{
	/** Null: no picture, or not yet. Ask in each frame in which somebody can see it (Chapter 72b). */
	using PictureSource = std::function<const VizEngine::Texture*(const std::string& id)>;

	/** In the middle of this area, as large as possible. A texture can be wide or high. */
	void DrawPicture(const VizEngine::Texture& picture, const ImVec2& corner, const ImVec2& size);

	/** The picture or the icon of its kind, as an item of this size. */
	void DrawAsset(const VizEngine::Texture* picture, AssetKind kind, float size);

	/** For a tooltip. @param side The longer one */
	void DrawLargePicture(const VizEngine::Texture& picture, float side);
}
```

**Create `Editor/src/Panels/AssetPicture.cpp`:**

```cpp
// Editor/src/Panels/AssetPicture.cpp

#define IMGUI_DEFINE_MATH_OPERATORS  // For + with ImVec2
#include "AssetPicture.h"
#include "AssetDrag.h"

#include <VizEngine/OpenGL/Texture.h>

#include <imgui.h>
#include <imgui_internal.h>  // Calculating with ImVec2

#include <algorithm>
#include <cfloat>

namespace Editor
{
	static ImVec2 GetPixels(const VizEngine::Texture& picture)
	{
		return ImVec2(static_cast<float>(picture.GetWidth()), static_cast<float>(picture.GetHeight()));
	}

	void DrawPicture(const VizEngine::Texture& picture, const ImVec2& corner, const ImVec2& size)
	{
		const ImVec2 pixels = GetPixels(picture);
		const ImVec2 area = pixels * std::min(size.x / pixels.x, size.y / pixels.y);
		const ImVec2 place = corner + 0.5f * (size - area);
		// OpenGL has the lowest row first
		ImGui::GetWindowDrawList()->AddImageRounded(static_cast<ImTextureID>(picture.GetID()), place, place + area, ImVec2(0.0f, 1.0f), ImVec2(1.0f, 0.0f),
			IM_COL32_WHITE, ImGui::GetStyle().FrameRounding);
	}

	void DrawAsset(const VizEngine::Texture* picture, AssetKind kind, float size)
	{
		const ImVec2 corner = ImGui::GetCursorScreenPos(), area(size, size);
		ImGui::Dummy(area);
		if (picture)
		{
			DrawPicture(*picture, corner, area);
			return;
		}
		const char* icon = GetIcon(kind);
		const float letter = std::min(ImGui::GetFontSize(), 0.7f * size);
		const ImVec2 text = ImGui::GetFont()->CalcTextSizeA(letter, FLT_MAX, 0.0f, icon);
		ImGui::GetWindowDrawList()->AddText(ImGui::GetFont(), letter, corner + 0.5f * (area - text), ImGui::GetColorU32(ImGuiCol_TextDisabled), icon);
	}

	void DrawLargePicture(const VizEngine::Texture& picture, float side)
	{
		const ImVec2 pixels = GetPixels(picture);
		ImGui::Image(static_cast<ImTextureID>(picture.GetID()), pixels * (side / std::max(pixels.x, pixels.y)), ImVec2(0.0f, 1.0f), ImVec2(1.0f, 0.0f));
	}
}
```

`PictureSource` is a function. The fields and the list do not have to know `Previews`. The rule from **Chapter 72b** stays: a picture is made only if somebody asks for it, so ask only for what is visible.

**Update `Editor/src/Panels/AssetPanel.cpp`:**

```diff
 #define IMGUI_DEFINE_MATH_OPERATORS  // For + with ImVec2
 #include "AssetPanel.h"
 #include "AssetDrag.h"
+#include "AssetPicture.h"
 #include "Core/SceneEditing.h"
 #include "FieldWidgets.h"
 #include "Icons.h"
...
 		const bool canShow = Previews::CanShow(item.Kind) && !item.IsMissing;
 		if (const VizEngine::Texture* picture = canShow ? Pictures.Get(item.ID, ImGui::GetTime()) : nullptr)
 		{
-			// As large as possible. A texture can be wide or high (Chapter 72c)
-			const ImVec2 pixels(static_cast<float>(picture->GetWidth()), static_cast<float>(picture->GetHeight()));
-			const ImVec2 area = pixels * std::min(size.x / pixels.x, size.y / pixels.y);
-			const ImVec2 place = corner + 0.5f * (size - area);
-			// OpenGL has the lowest row first
-			list->AddImageRounded(static_cast<ImTextureID>(picture->GetID()), place, place + area, ImVec2(0.0f, 1.0f), ImVec2(1.0f, 0.0f),
-				IM_COL32_WHITE, ImGui::GetStyle().FrameRounding);
+			Editor::DrawPicture(*picture, corner, size);  // Chapter 72g
 			return;
 		}
 		const float iconSize = 0.45f * size.x;
...
 		if (Pictures.Options.ShowLarge && Previews::CanShow(item.Kind) && !item.IsMissing)
 		{
 			if (const VizEngine::Texture* picture = Pictures.Get(item.ID, ImGui::GetTime()))
-			{
-				const ImVec2 pixels(static_cast<float>(picture->GetWidth()), static_cast<float>(picture->GetHeight()));
-				const float side = Pictures.Options.LargeSize * ImGui::GetFontSize();
-				ImGui::Image(static_cast<ImTextureID>(picture->GetID()), pixels * (side / std::max(pixels.x, pixels.y)), ImVec2(0.0f, 1.0f), ImVec2(1.0f, 0.0f));
-			}
+				DrawLargePicture(*picture, Pictures.Options.LargeSize * ImGui::GetFontSize());
 		}
 		ImGui::TextUnformatted(item.ID.c_str());
 		if (m_Facts.first != item.ID || ImGui::IsWindowAppearing())
```

### The list

**Update `Editor/src/Panels/Picker.h`:**

```diff
 // Chapter 70: Inspector — a list with a search, for long lists.

 #pragma once
+
+#include "AssetPicture.h"

 #include <entt/entity/entity.hpp>

...
 		std::string Folder = {};  // Dim, after the name
 		const char* Icon = nullptr;
 		entt::entity Entity = entt::null;  // If it stands for one
+		std::string Asset = {};            // Or its ID, for a picture (Chapter 72g)
 	};

 	/** Only one can be open at a time, so one object serves all fields of a panel. */
 	class Picker
 	{
 	public:
+		PictureSource GetPicture;  // Without it, there are only names (Chapter 72g)
+
 		/**
 		 * Looks like a field with an arrow, and opens the list.
 		 * @param list Runs only when the list opens, because it can look at all entities or files
...
 		const PickerItem& GetChosen() const { return m_Chosen; }

 	private:
+		void DrawTooltip(const PickerItem& item) const;
+
 		std::vector<PickerItem> m_Items;
 		PickerItem m_Chosen;
 		char m_Search[256] = "";
```

**Update `Editor/src/Panels/Picker.cpp`:**

```diff
 		const PickerItem* chosen = isEnter && !found.empty() && (!canType || found.size() == 1) ? found.front() : nullptr;
 		PickerItem typed;
 		typed.Name = m_Search;
+		// Chapter 72g
+		const bool hasPictures = GetPicture && std::any_of(m_Items.begin(), m_Items.end(), [](const PickerItem& item) { return !item.Asset.empty(); });
+		const float height = hasPictures ? 2.4f * ImGui::GetFontSize() : ImGui::GetTextLineHeight();
 		// As high as the whole list, so that it does not jump during a search
-		const size_t lines = std::clamp(m_Items.size() + (canType ? 1 : 0), size_t(1), size_t(14));
-		if (ImGui::BeginChild("Items", ImVec2(0.0f, static_cast<float>(lines) * ImGui::GetTextLineHeightWithSpacing())))
+		const size_t lines = std::clamp(m_Items.size() + (canType ? 1 : 0), size_t(1), size_t(hasPictures ? 9 : 14));
+		if (ImGui::BeginChild("Items", ImVec2(0.0f, static_cast<float>(lines) * (height + ImGui::GetStyle().ItemSpacing.y))))
 		{
 			if (canType && m_Search[0] != '\0' && (ImGui::Selectable(("Use \"" + typed.Name + "\"").c_str()) || (isEnter && !chosen)))
 				chosen = &typed;

 			ImGuiListClipper clipper;
-			clipper.Begin(static_cast<int>(found.size()));
+			clipper.Begin(static_cast<int>(found.size()), height + ImGui::GetStyle().ItemSpacing.y);
 			while (clipper.Step())
 			{
 				for (int i = clipper.DisplayStart; i < clipper.DisplayEnd; i++)
 				{
 					ImGui::PushID(i);
-					if (ImGui::Selectable("##Item"))
+					if (ImGui::Selectable("##Item", false, ImGuiSelectableFlags_None, ImVec2(0.0f, height)))
 						chosen = found[i];
+					if (hasPictures)
+						DrawTooltip(*found[i]);
 					ImGui::SameLine(0.0f, 0.0f);
+					if (hasPictures)
+					{
+						const std::string& asset = found[i]->Asset;
+						if (asset.empty()) ImGui::Dummy(ImVec2(height, height));  // "None"
+						else DrawAsset(GetPicture(asset), GetAssetKind(asset), height);
+						ImGui::SameLine();
+						// The folder is below the name
+						const float text = (found[i]->Folder.empty() ? 1.0f : 2.0f) * ImGui::GetTextLineHeight();
+						ImGui::SetCursorPosY(ImGui::GetCursorPosY() + 0.5f * (height - text));
+						ImGui::PushStyleVarY(ImGuiStyleVar_ItemSpacing, 0.0f);
+						ImGui::BeginGroup();
+					}
 					if (found[i]->Icon)
 					{
 						// The icons are not equally wide, but the names begin at the same place
...
 					ImGui::TextUnformatted(found[i]->Name.c_str());
 					if (!found[i]->Folder.empty())
 					{
-						ImGui::SetItemTooltip("%s%s", found[i]->Folder.c_str(), found[i]->Name.c_str());
-						ImGui::SameLine();
+						if (!hasPictures)
+						{
+							ImGui::SetItemTooltip("%s%s", found[i]->Folder.c_str(), found[i]->Name.c_str());
+							ImGui::SameLine();
+						}
 						ImGui::TextDisabled("%s", found[i]->Folder.c_str());
+					}
+					if (hasPictures)
+					{
+						ImGui::PopStyleVar();  // Not for the space below the line
+						ImGui::EndGroup();
 					}
 					ImGui::PopID();
 				}
...
 		ImGui::EndCombo();
 		return chosen != nullptr;
 	}
+
+	// Chapter 72g
+	void Picker::DrawTooltip(const PickerItem& item) const
+	{
+		if (item.Asset.empty() || !ImGui::BeginItemTooltip()) return;
+		if (const VizEngine::Texture* picture = GetPicture(item.Asset))
+			DrawLargePicture(*picture, 16.0f * ImGui::GetFontSize());
+		ImGui::TextUnformatted(item.Asset.c_str());
+		ImGui::EndTooltip();
+	}
 }
```

- **The clipper does the hard part.** It gives us only the visible lines. With 1,000 textures, the list asks for 9 pictures, not for 1,000.
- **The folder is below the name.** With a picture in front of them, both do not fit into one line, and you would see the beginning of a folder and no name.
- **A list without assets stays as it was.** Entities and components have an empty `Asset`.
- **`PopStyleVar()` comes before `EndGroup()`.** The group ends the line, and the next line should keep its normal distance. The clipper has calculated with it.

### The fields

**Update `Editor/src/Panels/FieldWidgets.h`:**

```diff
 		bool KeepProportions = false;
 		bool ColorAxes = true;
 		int Digits = 3;
+		bool Pictures = true;  // Of assets, in the fields and in their lists (Chapter 72g)
 	};

 	/** The end of a text that is too long, after three dots. Not wider than this. */
...
 	public:
 		/** Selects the entity that a field points to. */
 		std::function<void(entt::entity)> Show;
+
+		PictureSource GetPicture;  // Chapter 72g

 		/** Before the first field of a frame. Ends a change whose widget has lost the mouse or the keyboard, or is gone. */
 		void Begin(VizEngine::Scene& scene, const FieldOptions& options);
...
 		template <typename Asset> void DrawValue(std::shared_ptr<Asset>* value);
 		template <typename Element> void DrawValue(std::vector<Element>* list);  // Only the line with the count (Chapter 70d)

+		void DrawPicture(const std::string& id, AssetKind kind);  // Chapter 72g
 		void DrawNumber(int index, float width);
 		void StartChange(unsigned int id, int index, bool isTyping);
 		void EndChange();
```

**Update `Editor/src/Panels/FieldWidgets.cpp`:**

```diff
 	{
 		m_Scene = &scene;
 		m_Options = &options;
+		m_Picker.GetPicture = options.Pictures ? GetPicture : PictureSource();  // Chapter 72g
 		// Here, because ImGui itself takes the number away from the mouse when somebody presses Escape
 		if (m_ActiveID != 0 && !m_IsTyping && ImGui::IsKeyPressed(ImGuiKey_Escape, false))
 		{
...
 	{
 		const size_t slash = id.rfind('/', id.find('#'));
 		const size_t name = id.starts_with("builtin/") || slash == std::string::npos ? 0 : slash + 1;
-		return { id.substr(name), id.substr(0, name) };
+		PickerItem item{ id.substr(name), id.substr(0, name) };
+		item.Asset = id;  // Chapter 72g
+		return item;
 	}

 	// Files of one set often differ only at the end, such as brick_diff.jpg and brick_rough.jpg (Chapter 70c)
...
 			return Assets::GetTexture(id, use);
 		else
 			return Assets::GetSky(id);
+	}
+
+	// In front of the field, which gets the rest of the width (Chapter 72g)
+	void FieldWidgets::DrawPicture(const std::string& id, AssetKind kind)
+	{
+		const float size = ImGui::GetFrameHeight(), gap = ImGui::GetStyle().ItemInnerSpacing.x;
+		const float width = ImGui::CalcItemWidth() - size - gap;
+		const VizEngine::Texture* picture = id.empty() || !GetPicture ? nullptr : GetPicture(id);
+		DrawAsset(picture, kind, size);
+		if (picture && ImGui::BeginItemTooltip())
+		{
+			DrawLargePicture(*picture, 16.0f * ImGui::GetFontSize());
+			ImGui::EndTooltip();
+		}
+		ImGui::SameLine(0.0f, gap);
+		ImGui::SetNextItemWidth(width);
 	}

 	template <typename Asset>
...
 		if (m_IsMixed)
 			preview = s_Mixed;

+		if (!isTexture && m_Options->Pictures)
+			DrawPicture(m_IsMixed ? "" : id, KindOf<std::shared_ptr<Asset>>);  // Chapter 72g
 		if constexpr (isTexture)  // Chapter 70c
 		{
 			const float size = ImGui::GetFrameHeight(), gap = ImGui::GetStyle().ItemInnerSpacing.x;
...
 		std::string preview = value->Path.empty() ? "None" : ToItem(value->Path).Name;
 		if (!value->Path.empty() && !std::filesystem::exists(VizEngine::Paths::Resolve(value->Path))) preview += " (missing)";
 		if (m_IsMixed) preview = s_Mixed;
+		if (m_Options->Pictures)
+			DrawPicture(m_IsMixed ? "" : value->Path, AssetKind::Scene);  // Chapter 72g
 		preview = FitEnd(preview, ImGui::CalcItemWidth() - ImGui::GetFrameHeight() - 2.0f * ImGui::GetStyle().FramePadding.x);
 		const bool isChosen = m_Picker.Draw("##Scene", preview, [value]
 		{
```

Fields with a texture have a picture since **Chapter 70c**. They show the texture itself, because it is already loaded. For all others, `DrawPicture()` puts one in front.

**Update `Editor/src/Panels/InspectorPanel.h`:**

```diff
 		 */
 		InspectorPanel(std::function<void(entt::entity)> show, std::function<void(const ChangeLine&, entt::entity)> apply)
 			: m_Apply(std::move(apply)) { m_Widgets.Show = std::move(show); }
+
+		void SetPictures(PictureSource source) { m_Widgets.GetPicture = std::move(source); }  // Chapter 72g

 		void Draw(bool& isOpen, VizEngine::Scene& scene, const Selection& selection, const Theme& theme, const PartChangeMap& changes, const std::vector<std::string>& changedMaterials, EditingOptions& editing);
 		void DescribeOptions(VizEngine::FieldFile& file);
```

**Update `Editor/src/Panels/InspectorPanel.cpp`:**

```diff
 			.Field("Colored Axes", &InspectorOptions::ColorAxes)
 			.Field("Digits", &InspectorOptions::Digits, { 0.0f, 6.0f }).Help("After the decimal point")
 			.Field("Count from Zero", &InspectorOptions::CountFromZero).Help("The first element of a list has the number 0, as in the code")
+			.Field("Pictures", &InspectorOptions::Pictures).Help("Of meshes, materials, textures, skies, prefabs and scenes, in fields and lists")
 			.Hidden("Closed", &InspectorOptions::Closed);
 	}
 }
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_FileCommands.ImportAgain = [this](const std::vector<std::string>& paths) { m_Import.ImportAgain(paths); };
 		m_FileCommands.GetSource = [this](const std::string& path) { return m_Import.Sources.Get(path); };
 		m_FileCommands.OnRenamed = [this](const NewNames& names) { m_Import.Sources.Rename(names); };
+		// Chapter 72g
+		m_Inspector.SetPictures([this](const std::string& id) -> const VizEngine::Texture*
+		{
+			return Previews::CanShow(GetAssetKind(id)) ? m_Assets.Pictures.Get(id, ImGui::GetTime()) : nullptr;
+		});
 		m_Entities.ShowAsset = m_Inspector.ShowAsset = [this](const std::string& id) { ShowAsset(id); };
 	}

```

The panels share the pictures of the browser, so each one is made only once.

### Assets without a file

If you build now without the next two changes and open the list of the field "Mesh", the console fills with errors. This list has `builtin/cube` and its friends. The engine makes them, and there is no file. In the browser, nobody has ever seen them, so nobody has asked for their pictures.

**Update `Editor/src/Core/AssetFiles.cpp`:**

```diff

 	FilesBehind AssetFiles::Look(const std::string& id)
 	{
+		if (id.starts_with("builtin/")) return { {}, "The engine makes it", fs::file_time_type::min() };  // Chapter 72g
+
 		// The list grows while we go through it. Nothing gets into it twice, so a circle ends
 		FilesBehind result{ { GetFile(id) }, "", fs::file_time_type::min() };
 		for (size_t i = 0; i < result.Files.size(); i++)
```

**Update `Editor/src/Core/PictureFolder.cpp`:**

```diff
 	{
 		// All projects share the folder, so the whole path counts. FNV-1a, because std::hash can be different in each program
 		const std::string file = GetFile(id);
+		const std::string whole = id.starts_with("builtin/") ? id : Paths::ToUtf8(Paths::Resolve(file)) + id.substr(file.size());  // Chapter 72g
 		uint64_t hash = 14695981039346656037ull;
-		for (const char letter : Paths::ToUtf8(Paths::Resolve(file)) + id.substr(file.size()) + "\n" + s_Version + "\n" + stamp)
+		for (const char letter : whole + "\n" + s_Version + "\n" + stamp)
 			hash = (hash ^ static_cast<unsigned char>(letter)) * 1099511628211ull;
 		char name[32];
 		std::snprintf(name, sizeof(name), "%016llx.png", static_cast<unsigned long long>(hash));
```

The second one is less visible. The name of a picture on the disk comes from the path of its file. Without a file, this path was empty for all of them, and the cube, the plane and the sphere would have shared one picture.

**Update `Tests/src/ThumbnailTests.cpp`:**

```diff
 	CHECK(file != GetPictureFile(Folder, "assets/a.glb#mesh/2", "1"));
 	CHECK(file != GetPictureFile(Folder, "assets/a.glb#mesh/1", "2"));

+	CHECK(GetPictureFile(Folder, "builtin/cube", "1") != GetPictureFile(Folder, "builtin/plane/2/1", "1"));  // Chapter 72g
+
 	// Another project has other files with the same IDs
 	fs::create_directories(Folder / "second");
 	Write("Second.vizproject", R"({ "name": "Second", "assets": "second" })");
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Panels/AssetDrag.h
     src/Panels/AssetPanel.cpp
     src/Panels/AssetPanel.h
+    src/Panels/AssetPicture.cpp
+    src/Panels/AssetPicture.h
     src/Panels/FieldWidgets.cpp
     src/Panels/FieldWidgets.h
     src/Panels/FileDialog.cpp
```

---

## Step 2: Materials Without an Entity

All functions for values work with entities. `HasSameValue()`, `SetValue()`, the dash for different values, a drag on a number, copy and paste: each one gets a list of entities, and the way from there to the value. In **Chapter 70c**, this way became one step longer, for the values of a material.

We could write all of them again for materials. Or we give each chosen material an entity:

**Update `Editor/src/Core/MaterialEditing.h`:**

```diff

 #pragma once

+#include "AssetFiles.h"
 #include "FieldEditing.h"

 #include <VizEngine/Core/Scene.h>
...

 	/** The entities get copies that belong to the scene. Those that share a material now still do afterwards. */
 	void MakeUnique(entt::registry& registry, const Entities& entities, const VizEngine::ComponentType& owner, const VizEngine::ComponentField& link);
+
+	// ----- Chapter 72g -----
+
+	/** Everybody in the scene who has one of these. */
+	Entities FindMaterialUsers(VizEngine::Scene& scene, const std::vector<std::string>& ids);
+
+	/**
+	 * Materials that the user has chosen by their IDs. All our functions for values work with entities,
+	 * so each material gets one, in a scene that nobody sees.
+	 */
+	class ChosenMaterials
+	{
+	public:
+		/** The first one is the main one. */
+		void Set(const std::vector<std::string>& ids);
+
+		/** Once per frame. The materials can be other objects now (Chapter 72d), and their files can be gone. */
+		void Update();
+		void Rename(const NewNames& names);
+
+		bool IsEmpty() const { return m_IDs.empty(); }
+		const std::vector<std::string>& GetIDs() const { return m_IDs; }
+		VizEngine::Scene& GetScene() { return m_Scene; }
+		const Entities& GetEntities() const { return m_Entities; }
+
+		// The field with the material
+		static const VizEngine::ComponentType& GetOwner();
+		static const VizEngine::ComponentField& GetLink();
+
+	private:
+		std::vector<std::string> m_IDs;
+		VizEngine::Scene m_Scene;
+		Entities m_Entities;
+	};
 }
```

**Update `Editor/src/Core/MaterialEditing.cpp`:**

```diff

 #include "MaterialEditing.h"

+#include "AssetList.h"
+
 #include <VizEngine/Core/Assets.h>
+#include <VizEngine/Core/Components.h>
+#include <VizEngine/Core/Paths.h>
 #include <VizEngine/Core/Prefab.h>

 #include <algorithm>
+#include <filesystem>
 #include <map>
 #include <memory>
 #include <set>
...
 	static std::shared_ptr<Material>& GetMaterial(entt::registry& registry, entt::entity entity, const ComponentType& owner, const ComponentField& link)
 	{
 		return *std::get<std::shared_ptr<Material>*>(link.Get(owner.Find(registry, entity)));
+	}
+
+	static Entities FindUsers(VizEngine::Scene& scene, const std::set<std::shared_ptr<Material>>& materials)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		Entities users;
+		std::vector<std::pair<const ComponentType*, const ComponentField*>> links;
+		for (const ComponentType& type : VizEngine::ComponentRegistry::GetAll())
+			for (const ComponentField& field : type.Fields)
+				if (field.IsMaterial) links.emplace_back(&type, &field);
+		for (entt::entity entity : registry.view<entt::entity>())
+		{
+			bool isUser = false;
+			for (const auto& [type, field] : links)
+			{
+				if (!type->Has(registry, entity)) continue;
+				VizEngine::ForEachValue<std::shared_ptr<Material>>(field->Get(type->Find(registry, entity)),  // Also in a list (Chapter 70d)
+					[&](const std::shared_ptr<Material>& material, int) { isUser |= materials.contains(material); });
+			}
+			if (isUser) users.push_back(entity);
+		}
+		return users;
 	}

 	MaterialInfo DescribeMaterials(VizEngine::Scene& scene, const Entities& entities, const ComponentType& owner, const ComponentField& link)
...
 		}
 		info.Count = static_cast<int>(materials.size());
 		info.Files = { files.begin(), files.end() };
-
-		std::vector<std::pair<const ComponentType*, const ComponentField*>> links;
-		for (const ComponentType& type : VizEngine::ComponentRegistry::GetAll())
-			for (const ComponentField& field : type.Fields)
-				if (field.IsMaterial) links.emplace_back(&type, &field);
-		for (entt::entity entity : registry.view<entt::entity>())
-		{
-			bool isUser = false;
-			for (const auto& [type, field] : links)
-			{
-				if (!type->Has(registry, entity)) continue;
-				VizEngine::ForEachValue<std::shared_ptr<Material>>(field->Get(type->Find(registry, entity)),  // Also in a list (Chapter 70d)
-					[&](const std::shared_ptr<Material>& material, int) { isUser |= materials.contains(material); });
-			}
-			if (isUser) info.Users.push_back(entity);
-		}
+		info.Users = FindUsers(scene, materials);
 		return info;
 	}

...
 			material = copy;
 		}
 	}
+
+	// =========================================================================
+	// Materials without an entity (Chapter 72g)
+	// =========================================================================
+
+	Entities FindMaterialUsers(VizEngine::Scene& scene, const std::vector<std::string>& ids)
+	{
+		std::set<std::shared_ptr<Material>> materials;
+		for (const std::string& id : ids) materials.insert(VizEngine::Assets::GetMaterial(id));
+		return FindUsers(scene, materials);
+	}
+
+	const ComponentType& ChosenMaterials::GetOwner() { return *VizEngine::ComponentRegistry::Find("MeshRenderer"); }
+
+	const ComponentField& ChosenMaterials::GetLink()
+	{
+		const std::vector<ComponentField>& fields = GetOwner().Fields;
+		return *std::find_if(fields.begin(), fields.end(), [](const ComponentField& field) { return field.IsMaterial; });
+	}
+
+	void ChosenMaterials::Set(const std::vector<std::string>& ids)
+	{
+		if (ids == m_IDs) return;
+		m_IDs = ids;
+		m_Scene.Clear();
+		m_Entities.clear();
+		for (const std::string& id : m_IDs)
+		{
+			m_Entities.push_back(m_Scene.Create(id));
+			m_Scene.GetRegistry().emplace<VizEngine::MeshRenderer>(m_Entities.back()).Surface = VizEngine::Assets::GetMaterial(id);
+		}
+	}
+
+	void ChosenMaterials::Update()
+	{
+		std::vector<std::string> ids = m_IDs;
+		std::error_code error;
+		std::erase_if(ids, [&](const std::string& id) { return !std::filesystem::exists(VizEngine::Paths::Resolve(GetFile(id)), error); });
+		Set(ids);
+		for (size_t i = 0; i < m_IDs.size(); i++)
+			m_Scene.GetRegistry().get<VizEngine::MeshRenderer>(m_Entities[i]).Surface = VizEngine::Assets::GetMaterial(m_IDs[i]);
+	}
+
+	void ChosenMaterials::Rename(const NewNames& names)
+	{
+		std::vector<std::string> ids = m_IDs;
+		for (std::string& id : ids) id = GetNewName(id, names);
+		Set(ids);
+	}
 }
```

- **The scene is empty except for these entities.** They have a `MeshRenderer` without a mesh. Nobody draws this scene, and it is never saved.
- **The material is the real one.** `Assets::GetMaterial()` gives the same object that the entities of the open scene have. So a change is visible in the viewport in the same frame. Saving and undo look at all loaded materials since **Chapter 70c** and **Chapter 70e**, and they need no change.
- **`Update()` asks for the material again in each frame.** After a file has a new name, `Assets` has another object for it (**Chapter 72d**). An old pointer would go on to work, but your changes would go nowhere.
- **`Set()` does nothing for the same IDs.** A drag on a number remembers its entities. If they were new in each frame, no drag would survive.

The search for users existed already, inside of `DescribeMaterials()`. It is now a function that both can call.

**Update `Tests/src/MaterialEditingTests.cpp`:**

```diff
 	Assets::ReadChangedMaterials("");  // From a copy without materials
 	Assets::ReadChangedMaterials("[ 1 ]");
 }
+
+// =============================================================================
+// Chapter 72g: Materials without an entity
+// =============================================================================
+
+TEST_CASE_FIXTURE(MaterialFixture, "A chosen material needs no entity in the scene")
+{
+	std::ofstream(Folder / "assets/wood.material") << R"({ "roughness": 0.25 })";
+	const std::string wood = "assets/wood.material";
+	CHECK(FindMaterialUsers(TestScene, { wood }).empty());
+	const std::vector<std::string> both{ wood, Brick };
+	CHECK(FindMaterialUsers(TestScene, both).size() == 2);  // A and B
+
+	ChosenMaterials chosen;
+	CHECK(chosen.IsEmpty());
+	chosen.Set({ wood, Brick });
+	REQUIRE(chosen.GetEntities().size() == 2);
+	SetValue(chosen.GetScene().GetRegistry(), chosen.GetEntities(), Place("Roughness"), 0.5f);
+	CHECK(Assets::GetMaterial(wood)->Roughness == 0.5f);
+	CHECK(Get(A).Roughness == 0.5f);
+	CHECK(FindMaterialUsers(TestScene, both).size() == 2);  // Not those that nobody sees
+
+	Document.Compare();
+	CHECK(Document.IsChanged());
+	REQUIRE(Document.Save("assets/a.scene"));
+	CHECK(Read(wood).find("0.5") != std::string::npos);
+}
+
+TEST_CASE_FIXTURE(MaterialFixture, "Chosen materials follow their files")
+{
+	ChosenMaterials chosen;
+	chosen.Set({ Brick });
+	const NewNames names{ { Brick, "assets/stone.material" } };
+	fs::rename(Folder / Brick, Folder / "assets/stone.material");
+	Assets::Rename([&](const std::string& id) { return GetNewName(id, names); });
+	chosen.Rename(names);
+	chosen.Update();
+	REQUIRE(chosen.GetIDs() == Names{ "assets/stone.material" });
+	const auto shown = chosen.GetScene().GetRegistry().get<MeshRenderer>(chosen.GetEntities().front()).Surface;
+	CHECK(shown == Assets::GetMaterial("assets/stone.material"));
+	CHECK(shown->Roughness == 0.75f);
+
+	fs::remove(Folder / "assets/stone.material");
+	chosen.Update();
+	CHECK(chosen.IsEmpty());
+}
```

One text needs a correction. The history says "Roughness of 2 entities" if you change two bricks at once. They are not entities:

**Update `Editor/src/Core/History.cpp`:**

```diff

 		std::string GetWho() const
 		{
-			if (Entities.size() != 1) return std::to_string(Entities.size()) + " entities";
+			if (Entities.size() != 1)
+			{
+				// Sorted by IDs. Materials have none (Chapter 72g)
+				const bool areMaterials = !Entities.empty() && Entities.rbegin()->first == VizEngine::UUID();
+				return std::to_string(Entities.size()) + (areMaterials ? " materials" : " entities");
+			}
 			const std::string& name = Entities.begin()->second;
 			return name.empty() ? "an entity" : name;
 		}
```

**Update `Tests/src/HistoryTests.cpp`:**

```diff
 		{ "Created Group", [&] { GroupEntities(TestScene, { Get("Lamp"), Get("Box") }, options); } },
 		{ "Deleted Lamp 2", [&] { DeleteEntities(TestScene, { Get("Lamp 2") }); } },
 		{ "Roughness of brick", [&] { GetMaterial("Box").Roughness = 0.1f; } },
+		{ "AO of 2 materials", [&] { GetMaterial("Box").AO = GetMaterial("Sign").AO = 0.5f; } },
 		{ "Metallic of Mine", [&] { GetMaterial("Own").Metallic = 1.0f; } },
 		{ "Base Color of Tin", [&] { GetMaterial("Sign").BaseColor.r = 0.2f; } },
 		{ "Deleted Sign", [&] { DeleteEntities(TestScene, { TestScene.GetChildren(Get("Post")).front() }); } },
```

---

## Step 3: The Click

**Update `Editor/src/Core/Selection.h`:**

```diff
 		void Add(const VizEngine::UUID& id) { m_IDs[id] = m_Next++; }
 		void Remove(const VizEngine::UUID& id) { m_IDs.erase(id); }

+		/** False if somebody has clicked in between, also on the same entity (Chapter 72g). */
+		bool IsSame(const Selection& other) const { return m_IDs == other.m_IDs; }
+
 		bool Contains(const VizEngine::UUID& id) const { return m_IDs.contains(id); }
 		size_t GetCount() const { return m_IDs.size(); }

```

`Selection` gives each entity a number that counts up (**Chapter 69**). So a second click on the same entity makes another selection, and undo, which brings back a copy, makes the same one. This is exactly the difference that we need.

**Update `Tests/src/HierarchyTests.cpp`:**

```diff
 	CHECK(Selected.GetCount() == 1);
 }

+TEST_CASE_FIXTURE(HierarchyFixture, "A click on the same entity again is a new selection")
+{
+	Select(Lamp);
+	const Selection before = Selected;
+	CHECK(Selected.IsSame(before));
+	Select(Lamp);
+	CHECK_FALSE(Selected.IsSame(before));
+	Selected = before;  // As undo does it
+	CHECK(Selected.IsSame(before));
+}
+
 TEST_CASE_FIXTURE(HierarchyFixture, "The selection survives a scene that is loaded again")
 {
 	Select(Lamp);
```

**Update `Editor/src/Panels/AssetPanel.h`:**

```diff
 		std::function<void(const std::vector<std::string>& paths, const std::string& folder)> DrawFileMenu;
 		const ProjectUses* Uses = nullptr;
 		bool ShowsCode = true;  // In the tooltip
+
+		std::function<void(const std::vector<std::string>& ids)> ShowMaterials;  // Chapter 72g. The first one is the main one

 		void Load() { m_Places.Load(); Pictures.Angles.Load(); }

...
 		std::string m_Renamed;       // Its name is a text field
 		std::string m_NewName;       // Without the ending, which says what the file is
 		bool m_IsRenamingNew = false;
+		bool m_HasChosen = false;    // In this frame (Chapter 72g)
+		void ShowMaterialsLater();
 		std::string m_Pointed;       // The folder below the mouse (Chapter 72e)

 		std::function<void()> m_Next;  // After the list, because it can change it
```

**Update `Editor/src/Panels/AssetPanel.cpp`:**

```diff
 		else
 			DrawList(theme, *io);
 		ApplyRequests(*ImGui::EndMultiSelect());
+		ShowMaterialsLater();  // Chapter 72g
 		if (!ImGui::IsDragDropActive())
 			m_Dragged.clear();
 		m_ScrollTo.clear();
...
 	{
 		for (const ImGuiSelectionRequest& request : io.Requests)
 		{
+			m_HasChosen |= request.Selected;  // Also if it was selected before (Chapter 72g)
 			if (request.Type == ImGuiSelectionRequestType_SetAll)
 			{
 				m_Selected.clear();
...
 			if (request.Selected && last >= 0)
 				m_Main = m_Items[request.RangeDirection < 0 ? static_cast<int>(request.RangeFirstItem) : last].ID;
 		}
+	}
+
+	// Chapter 72g
+	void AssetPanel::ShowMaterialsLater()
+	{
+		if (!std::exchange(m_HasChosen, false) || GetAssetKind(m_Main) != AssetKind::Material || !m_Selected.contains(m_Main)) return;
+		std::vector<std::string> materials = GetSelected(m_Main);
+		std::erase_if(materials, [](const std::string& id) { return GetAssetKind(id) != AssetKind::Material; });
+		if (!materials.empty())
+			m_Next = [this, materials] { ShowMaterials(materials); };
 	}

 	// Whoever gets them takes what fits. Only a folder takes everything (Chapter 72d)
```

The multi-select of ImGui sends a request for each click, also if it changes nothing. This is the first case from above. It also waits until you release the button on something that is already selected, or until you begin to drag. So the third case works without any code.

`m_Main` has to be a material. If you select a material and a texture, and the texture was last, you do not want to edit a material.

**Update `Editor/src/Panels/InspectorPanel.h`:**

```diff
 #include <functional>
 #include <map>
 #include <string>
+#include <vector>

 namespace Editor
 {
...
 		InspectorPanel(std::function<void(entt::entity)> show, std::function<void(const ChangeLine&, entt::entity)> apply)
 			: m_Apply(std::move(apply)) { m_Widgets.Show = std::move(show); }

-		void SetPictures(PictureSource source) { m_Widgets.GetPicture = std::move(source); }  // Chapter 72g
+		// Chapter 72g
+		/** Material files instead of entities, until somebody selects entities again. The first one is the main one. */
+		void ShowMaterials(const std::vector<std::string>& ids) { m_Clicked = ids; }
+		void Rename(const NewNames& names);
+		void SetPictures(PictureSource source) { m_Widgets.GetPicture = std::move(source); }
+		bool CanWriteFiles = true;  // Not while the game plays

 		void Draw(bool& isOpen, VizEngine::Scene& scene, const Selection& selection, const Theme& theme, const PartChangeMap& changes, const std::vector<std::string>& changedMaterials, EditingOptions& editing);
 		void DescribeOptions(VizEngine::FieldFile& file);
...

 	private:
 		void DrawTop(const Selection& selection);
+		void DrawEntities(VizEngine::Scene& scene, const Theme& theme, const PartChangeMap& changes, EditingOptions& editing);
 		void DrawHeader(VizEngine::Scene& scene, const Theme& theme);
 		void DrawComponents(VizEngine::Scene& scene, const Theme& theme);
 		bool DrawSection(VizEngine::Scene& scene, const VizEngine::ComponentType& type, const Theme& theme, bool isSearch);
...
 		void DrawMaterialPlace(VizEngine::Scene& scene, const MaterialInfo& info, bool isChanged, const VizEngine::ComponentType& owner, const VizEngine::ComponentField& link, const Theme& theme);
 		bool DrawSectionHeader(const std::string& name, const std::string& title, bool isSearch);

+		// Chapter 72g
+		void ChooseTarget(const Selection& selection);
+		void DrawMaterialFiles(VizEngine::Scene& scene, const Theme& theme);
+		std::vector<std::string> m_Clicked;        // Empty: the selected entities
+		std::vector<std::string> m_LockedMaterials;
+		Selection m_LastSelection;
+		ChosenMaterials m_Materials;
+
 		FieldWidgets m_Widgets;
 		Entities m_Shown;             // New in each frame. The first one is the main one
 		std::function<void()> m_Next;  // Adds or removes components, when no widget needs them any more
```

**Update `Editor/src/Panels/InspectorPanel.cpp`:**

```diff

 	void InspectorPanel::Draw(bool& isOpen, Scene& scene, const Selection& selection, const Theme& theme, const PartChangeMap& changes, const std::vector<std::string>& changedMaterials, EditingOptions& editing)
 	{
-		m_Widgets.Begin(scene, Options);  // Also if nobody sees the panel, because a change can wait for its end
+		// Also if nobody sees the panel, because a change can wait for its end. It ends in the scene where it has begun (Chapter 72g)
+		m_Widgets.Begin(m_Materials.IsEmpty() ? scene : m_Materials.GetScene(), Options);
+		ChooseTarget(selection);
+		if (!m_Materials.IsEmpty())
+			m_Widgets.Begin(m_Materials.GetScene(), Options);
+		else
+			m_Widgets.Begin(scene, Options);
 		if (!isOpen) return;
 		if (!ImGui::Begin(Name, &isOpen))
 		{
...

 		if (m_IsLocked)
 			m_Locked.Update(scene);
-		m_IsLocked &= m_Locked.GetCount() > 0;  // All of them can be gone
+		m_IsLocked &= m_Locked.GetCount() > 0 || !m_LockedMaterials.empty();  // All of them can be gone
 		const Selection& shown = m_IsLocked ? m_Locked : selection;
 		m_Shown = shown.GetEntities(scene);
 		if (const auto main = std::find(m_Shown.begin(), m_Shown.end(), shown.GetMain()); main != m_Shown.end())
 			std::rotate(m_Shown.begin(), main, main + 1);
+		if (!m_Materials.IsEmpty()) m_Shown = m_Materials.GetEntities();  // Chapter 72g
 		m_Changed = CollectChanges(scene, m_Shown, changes);  // Chapter 70b
 		m_ChangedMaterials = changedMaterials;

 		DrawTop(selection);
-		if (m_Shown.empty())
+		if (!m_Materials.IsEmpty())
+			DrawMaterialFiles(scene, theme);  // Chapter 72g
+		else if (m_Shown.empty())
 			ImGui::TextDisabled("Nothing is selected");
 		else
-		{
-			// Another entity has other widgets, so that no text field goes on with the text of the last one
-			ImGui::PushID(static_cast<int>(entt::to_integral(m_Shown.front())));
-			DrawHeader(scene, theme);
-			DrawChangeList(scene, changes);
-			if (ImGui::BeginChild("Components"))
-				DrawComponents(scene, theme);
-			ImGui::EndChild();
-			DrawRemoveQuestion(scene, editing);
-			ImGui::PopID();
-		}
+			DrawEntities(scene, theme, changes, editing);
 		ImGui::End();

 		if (m_Next)
 			VizEngine::Engine::Get().RunGame(std::exchange(m_Next, nullptr));  // It can end behaviours (Chapter 71f)
+	}
+
+	void InspectorPanel::DrawEntities(Scene& scene, const Theme& theme, const PartChangeMap& changes, EditingOptions& editing)
+	{
+		// Another entity has other widgets, so that no text field goes on with the text of the last one
+		ImGui::PushID(static_cast<int>(entt::to_integral(m_Shown.front())));
+		DrawHeader(scene, theme);
+		DrawChangeList(scene, changes);
+		if (ImGui::BeginChild("Components"))
+			DrawComponents(scene, theme);
+		ImGui::EndChild();
+		DrawRemoveQuestion(scene, editing);
+		ImGui::PopID();
 	}

 	// =========================================================================
...
 		{
 			m_IsLocked = !m_IsLocked;
 			m_Locked = selection;
+			m_LockedMaterials = m_Clicked;  // Chapter 72g
 		}
 		ImGui::PopStyleColor();
 		ImGui::EndDisabled();
-		ImGui::SetItemTooltip("%s", m_IsLocked ? "Show what is selected" : "Stay with these entities, whatever is selected");
+		ImGui::SetItemTooltip("%s", m_IsLocked ? "Show what is selected" : m_Materials.IsEmpty() ? "Stay with these entities, whatever is selected" : "Stay with this material, whatever is selected");

 		ImGui::SameLine();
 		if (ImGui::Button(Icons::Options, ImVec2(button, 0.0f)))
...
 		if (ImGui::Button("Make Unique"))
 			m_Next = [this, &scene, &owner, &link] { MakeUnique(scene.GetRegistry(), m_Shown, owner, link); };
 		ImGui::SetItemTooltip("A material of its own, in the scene. The others keep the old one");
+	}
+
+	// =========================================================================
+	// Material files (Chapter 72g)
+	// =========================================================================
+
+	// What was clicked last. Undo brings back the selection too, but nobody has clicked
+	void InspectorPanel::ChooseTarget(const Selection& selection)
+	{
+		if (!m_LastSelection.IsSame(selection))
+			m_Clicked.clear();
+		m_LastSelection = selection;
+		m_Materials.Set(m_IsLocked ? m_LockedMaterials : m_Clicked);
+		m_Materials.Update();
+	}
+
+	void InspectorPanel::Rename(const NewNames& names)
+	{
+		for (auto* ids : { &m_Clicked, &m_LockedMaterials })
+			for (std::string& id : *ids) id = GetNewName(id, names);
+		m_Materials.Rename(names);
+	}
+
+	void InspectorPanel::DrawMaterialFiles(Scene& scene, const Theme& theme)
+	{
+		const std::vector<std::string>& ids = m_Materials.GetIDs();
+		const ComponentType& owner = ChosenMaterials::GetOwner();
+		const ComponentField& link = ChosenMaterials::GetLink();
+		const MaterialInfo info = DescribeMaterials(m_Materials.GetScene(), m_Shown, owner, link);
+		std::vector<std::string> changed;
+		for (const std::string& file : info.Files)
+			if (std::find(m_ChangedMaterials.begin(), m_ChangedMaterials.end(), file) != m_ChangedMaterials.end()) changed.push_back(file);
+
+		ImGui::PushID(ids.front().c_str());
+		ImGui::AlignTextToFramePadding();
+		ImGui::TextUnformatted(Icons::Palette);
+		ImGui::SameLine();
+		ImGui::TextUnformatted(ids.size() == 1 ? info.Name.c_str() : (std::to_string(ids.size()) + " materials").c_str());
+		ImGui::PushStyleColor(ImGuiCol_Text, ToColor(theme.DimText));
+		if (ids.size() == 1)
+			ImGui::TextWrapped("%s%s", ids.front().c_str(), changed.empty() ? "" : " (not saved)");
+		const size_t users = FindMaterialUsers(scene, ids).size();
+		if (users == 0)
+			ImGui::TextWrapped("Nobody in this scene uses %s", ids.size() == 1 ? "it" : "them");
+		else
+			ImGui::TextWrapped("Used by %zu %s in this scene", users, users == 1 ? "entity" : "entities");
+		if (!info.Fault.empty())
+			ImGui::TextWrapped("%s", info.Fault.c_str());
+		ImGui::PopStyleColor();
+
+		if (info.Fault.empty())
+		{
+			ImGui::BeginDisabled(changed.empty());
+			ImGui::BeginDisabled(!CanWriteFiles);
+			if (ImGui::Button("Save"))
+				for (const std::string& file : changed) VizEngine::Assets::SaveMaterials(file);
+			ImGui::EndDisabled();
+			ImGui::SetItemTooltip("Only this. Save Scene saves everything");
+			ImGui::SameLine();
+			if (ImGui::Button("Back to the File"))
+				for (const std::string& file : changed) VizEngine::Assets::RevertMaterials(file);
+			ImGui::SetItemTooltip("Throw away the values that are not saved");
+			ImGui::EndDisabled();
+		}
+
+		if (ImGui::BeginChild("Components"))
+		{
+			const ComponentType& type = VizEngine::GetMaterialType();
+			ImGui::BeginDisabled(!info.Fault.empty());
+			if (ImGui::BeginTable("Fields", 2, ImGuiTableFlags_Resizable | ImGuiTableFlags_NoBordersInBody))
+			{
+				ImGui::TableSetupColumn("Label", ImGuiTableColumnFlags_WidthStretch, 0.36f);
+				ImGui::TableSetupColumn("Value", ImGuiTableColumnFlags_WidthStretch, 0.64f);
+				for (const ComponentField& field : type.Fields)
+					if (PassesSearch(type, &field)) DrawField(m_Materials.GetScene(), { &type, &field, &owner, &link }, theme);
+				ImGui::EndTable();
+			}
+			ImGui::EndDisabled();
+		}
+		ImGui::EndChild();
+		ImGui::PopID();
 	}

 	// =========================================================================
```

- **`Begin()` is called twice.** You type a number, and click on a house without pressing Enter. The change has to end in the scene in which it has begun, and the inspector shows another one after `ChooseTarget()`. So the first call belongs to the old scene, and the second one to the new scene.
- **`ChooseTarget()` always stores the selection**, also if nobody sees the panel. Otherwise, it would find an old click later.
- **`DrawField()` is the function of Chapter 70.** It gets our scene and our entities, and does not notice a difference. This is why several materials, the dash and the pictures work at once.
- **The users are counted in the open scene.** In the hidden one, each material has exactly one.
- **A material inside a model** is shown too, in gray. `info.Fault` says why, as below an entity.
- **"Save" writes only these files.** Ctrl+S writes the scene and all materials, as before.

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_FileCommands.Import = [this](const std::string& folder) { m_Import.OpenDialog(folder); };
 		m_FileCommands.ImportAgain = [this](const std::vector<std::string>& paths) { m_Import.ImportAgain(paths); };
 		m_FileCommands.GetSource = [this](const std::string& path) { return m_Import.Sources.Get(path); };
-		m_FileCommands.OnRenamed = [this](const NewNames& names) { m_Import.Sources.Rename(names); };
+		m_FileCommands.OnRenamed = [this](const NewNames& names)
+		{
+			m_Import.Sources.Rename(names);
+			m_Inspector.Rename(names);  // Chapter 72g
+		};
 		// Chapter 72g
+		m_Assets.ShowMaterials = [this](const std::vector<std::string>& ids) { m_Inspector.ShowMaterials(ids); };
 		m_Inspector.SetPictures([this](const std::string& id) -> const VizEngine::Texture*
 		{
 			return Previews::CanShow(GetAssetKind(id)) ? m_Assets.Pictures.Get(id, ImGui::GetTime()) : nullptr;
...
 		if (wasStarting && !m_Play.IsPlaying())
 			m_SceneFiles.ShowMessage("The first scene cannot be loaded. The console says why.");
 		ReturnFromGame();  // Chapter 71g
-		m_Entities.CanWriteFiles = m_Hierarchy.CanAddAssets = m_Viewport.CanAddAssets = !m_Play.IsActive();
+		m_Entities.CanWriteFiles = m_Inspector.CanWriteFiles = m_Hierarchy.CanAddAssets = m_Viewport.CanAddAssets = !m_Play.IsActive();
 		m_Viewport.FrameColor = m_Play.IsActive() && m_Play.Options.ShowFrame ? std::optional(GetPlayColor()) : std::nullopt;
 		m_Game.FrameColor = m_Viewport.FrameColor;  // Chapter 71g

```

While the game plays, nothing writes files (**Chapter 71f**). The values can still be changed, and they go back when the game stops.

Build it, and click on a material.

---

## Step 4: A Ball to Look At

The studio from **Chapter 72b** has all we need: a scene, a light, a sky and a camera. It draws the pictures of the browser, one after the other. The inspector gets a studio of its own, with a scene that stays.

**Update `Editor/src/Core/Studio.h`:**

```diff
 {
 	inline constexpr int PictureSize = 512;  // Pixels of the longer side, for all pictures of assets (Chapter 72c)

+	inline constexpr const char* MaterialBall = "builtin/sphere/1/64";  // Chapter 72g
+
 	/** Where we look from, in degrees. 0 and 0: at the front. */
 	struct StudioAngle
 	{
 		float Yaw = 35.0f;
 		float Pitch = 20.0f;

+		void Turn(float yaw, float pitch);  // Chapter 72g
 		bool operator==(const StudioAngle&) const = default;
 	};

...
 	/**
 	 * Puts a model, a prefab, a mesh or a material into an empty scene, in the middle and always in the same size.
 	 * Lights and skies of a prefab do not come along.
+	 * @param shape The mesh for a material (Chapter 72g)
 	 * @param points Gets all points of its meshes, for FitCamera()
 	 * @return Why there is nothing to see, or an empty text
 	 */
-	std::string FillStudio(VizEngine::Scene& scene, const std::string& id, std::vector<glm::vec3>& points);
+	std::string FillStudio(VizEngine::Scene& scene, const std::string& id, std::vector<glm::vec3>& points, const std::string& shape = MaterialBall);

 	class Studio
 	{
...
 		glm::vec3 Background{ 0.07f };  // Before the tone mapping, like the background of a scene

 		/** Loads the asset if nobody has done it yet. */
-		std::string Fill(const std::string& id);
+		std::string Fill(const std::string& id, const std::string& shape = MaterialBall);

 		/** For the next frame. False if the scene is empty. It also loses its contents when the game is loaded again. */
 		bool Look(const StudioAngle& angle);
```

**Update `Editor/src/Core/Studio.cpp`:**

```diff
 		return camera;
 	}

-	std::string FillStudio(Scene& scene, const std::string& id, std::vector<glm::vec3>& points)
+	void StudioAngle::Turn(float yaw, float pitch)
+	{
+		Yaw = std::remainder(Yaw + yaw, 360.0f);
+		Pitch = std::clamp(Pitch + pitch, -85.0f, 85.0f);
+	}
+
+	std::string FillStudio(Scene& scene, const std::string& id, std::vector<glm::vec3>& points, const std::string& shape)
 	{
 		entt::registry& registry = scene.GetRegistry();
 		entt::entity object = entt::null;
 		if (GetAssetKind(id) == AssetKind::Material)
 		{
-			object = scene.Add(Assets::GetMesh("builtin/sphere/1/64"), "Material");
+			object = scene.Add(Assets::GetMesh(shape), "Material");
 			registry.get<VizEngine::MeshRenderer>(object).Surface = Assets::GetMaterial(id);
+			if (shape.starts_with("builtin/plane"))  // It lies on the ground. Nobody would see much of it
+				registry.get<VizEngine::Transform>(object).SetRotationDegrees(glm::vec3(90.0f, 0.0f, 0.0f));
 			if (Assets::GetBrokenFiles().contains(id)) return id + " cannot be loaded. The console says why.";
 		}
 		else
...
 		return cubemap ? std::make_shared<VizEngine::Sky>(cubemap) : nullptr;
 	}

-	std::string Studio::Fill(const std::string& id)
+	std::string Studio::Fill(const std::string& id, const std::string& shape)
 	{
 		if (!m_Scene)
 		{
...
 		}
 		Clear();
 		Scene& scene = m_Scene->Contents;
-		if (const std::string fault = FillStudio(scene, id, m_Points); !fault.empty())
+		if (const std::string fault = FillStudio(scene, id, m_Points, shape); !fault.empty())
 		{
 			Clear();
 			return fault;
```

A ball shows reflections well, but textures badly: they are bent, and they shrink at the poles. A wall is flat. So a material can also stand on a cube or a plane.

`Turn()` was in `Previews` before. Both studios need it now:

**Update `Editor/src/Core/Previews.h`:**

```diff

 		// One asset can be turned, and its picture follows in each frame
 		void StartTurning(const std::string& id, double time);
-		void Turn(float yaw, float pitch);
+		void Turn(float yaw, float pitch) { m_TurnedAngle.Turn(yaw, pitch); }
 		void StopTurning(double time);
 		const std::string& GetTurned() const { return m_Turned; }

```

**Update `Editor/src/Core/Previews.cpp`:**

```diff
 		m_TurnedAngle = Angles.Get(id);
 	}

-	void Previews::Turn(float yaw, float pitch)
-	{
-		m_TurnedAngle.Yaw = std::remainder(m_TurnedAngle.Yaw + yaw, 360.0f);
-		m_TurnedAngle.Pitch = std::clamp(m_TurnedAngle.Pitch + pitch, -85.0f, 85.0f);
-	}
-
 	void Previews::StopTurning(double time)
 	{
 		if (m_Turned.empty()) return;
```

**Update `Tests/src/PreviewTests.cpp`:**

```diff
 	list.Shrink(1, 4.0);
 	CHECK(list.GetCount() == 2);
 }
+
+// Chapter 72g
+TEST_CASE("The studio can be turned all around, but not over the top")
+{
+	StudioAngle angle{ 170.0f, 80.0f };
+	angle.Turn(20.0f, 30.0f);
+	CHECK(angle == StudioAngle{ -170.0f, 85.0f });
+}
```

**Update `Editor/src/Panels/InspectorPanel.h`:**

```diff
 #include "Core/MaterialEditing.h"
 #include "Core/SceneEditing.h"
 #include "Core/Selection.h"
+#include "Core/Studio.h"
 #include "Core/Theme.h"
 #include "FieldWidgets.h"

...

 #include <functional>
 #include <map>
+#include <memory>
 #include <string>
 #include <vector>

...
 	{
 		std::string Closed;  // Names of components and lists, with a comma after each one
 		bool CountFromZero = false;  // As in the code (Chapter 70d)
+		// Chapter 72g
+		enum { Ball, Cube, Plane, NoPreview };
+		int Preview = Ball;
+		float PreviewSize = 14.0f;   // In letters
 	};

 	class InspectorPanel
...
 		// Chapter 72g
 		void ChooseTarget(const Selection& selection);
 		void DrawMaterialFiles(VizEngine::Scene& scene, const Theme& theme);
+		void DrawPreview(const std::string& id);
 		std::vector<std::string> m_Clicked;        // Empty: the selected entities
 		std::vector<std::string> m_LockedMaterials;
 		Selection m_LastSelection;
 		ChosenMaterials m_Materials;
+		Studio m_Studio;
+		StudioAngle m_Angle;
+		bool m_HasTurned = false;
+		std::string m_Drawn;                       // What is in the studio
+		std::shared_ptr<VizEngine::Material> m_DrawnMaterial;
+		std::string m_PreviewFault;

 		FieldWidgets m_Widgets;
 		Entities m_Shown;             // New in each frame. The first one is the main one
```

**Update `Editor/src/Panels/InspectorPanel.cpp`:**

```diff
 		m_LastSelection = selection;
 		m_Materials.Set(m_IsLocked ? m_LockedMaterials : m_Clicked);
 		m_Materials.Update();
+		if (m_Materials.IsEmpty())
+		{
+			m_DrawnMaterial = nullptr;  // It counts as a user
+			m_Drawn.clear();
+			m_Studio.Clear();
+		}
 	}

 	void InspectorPanel::Rename(const NewNames& names)
...

 		if (ImGui::BeginChild("Components"))
 		{
+			DrawPreview(ids.front());
 			const ComponentType& type = VizEngine::GetMaterialType();
 			ImGui::BeginDisabled(!info.Fault.empty());
 			if (ImGui::BeginTable("Fields", 2, ImGuiTableFlags_Resizable | ImGuiTableFlags_NoBordersInBody))
...
 		}
 		ImGui::EndChild();
 		ImGui::PopID();
+	}
+
+	// The studio of Chapter 72b, but its scene stays, so every change is visible at once
+	void InspectorPanel::DrawPreview(const std::string& id)
+	{
+		if (Options.Preview == InspectorOptions::NoPreview) return;
+		static constexpr const char* shapes[] = { MaterialBall, "builtin/cube", "builtin/plane/2/1" };
+		const char* shape = shapes[Options.Preview];
+		const auto material = VizEngine::Assets::GetMaterial(id);
+		const std::string wanted = id + " " + shape;
+		if (wanted != m_Drawn || material != m_DrawnMaterial || (m_PreviewFault.empty() && !m_Studio.IsFilled()))
+		{
+			m_Drawn = wanted;
+			m_DrawnMaterial = material;
+			m_PreviewFault = m_Studio.Fill(id, shape);
+		}
+		if (!m_PreviewFault.empty()) return;  // The text above the preview says why
+		m_Studio.Look(m_Angle);
+
+		const float side = std::min(ImGui::GetContentRegionAvail().x, Options.PreviewSize * ImGui::GetFontSize());
+		ImGui::SetCursorPosX(ImGui::GetCursorPosX() + 0.5f * (ImGui::GetContentRegionAvail().x - side));
+		const ImVec2 corner = ImGui::GetCursorScreenPos();
+		if (const auto& picture = m_Studio.GetPicture())
+			DrawPicture(*picture, corner, ImVec2(side, side));
+		ImGui::InvisibleButton("##Preview", ImVec2(side, side));
+		if (ImGui::IsItemActive() && ImGui::IsMouseDragging(ImGuiMouseButton_Left, 0.0f))
+		{
+			m_HasTurned = true;
+			m_Angle.Turn(-0.7f * ImGui::GetIO().MouseDelta.x, 0.7f * ImGui::GetIO().MouseDelta.y);
+		}
+		if (ImGui::IsItemHovered() && ImGui::IsMouseDoubleClicked(ImGuiMouseButton_Left))
+			m_Angle = {};
+		if (ImGui::IsItemHovered())
+			ImGui::SetMouseCursor(ImGuiMouseCursor_ResizeAll);
+		if (!m_HasTurned)  // It covers what they want to see
+			ImGui::SetItemTooltip("Drag: turn. Double click: back to the front. Right click: another shape");
+		ImGui::OpenPopupOnItemClick("Shape", ImGuiPopupFlags_MouseButtonRight);
+		if (!ImGui::BeginPopup("Shape")) return;
+		for (const auto& [value, name] : { std::pair<int, const char*>{ InspectorOptions::Ball, "Ball" }, { InspectorOptions::Cube, "Cube" }, { InspectorOptions::Plane, "Plane" } })
+			if (ImGui::MenuItem(name, nullptr, Options.Preview == value)) Options.Preview = value;
+		ImGui::EndPopup();
 	}

 	// =========================================================================
...
 			.Field("Digits", &InspectorOptions::Digits, { 0.0f, 6.0f }).Help("After the decimal point")
 			.Field("Count from Zero", &InspectorOptions::CountFromZero).Help("The first element of a list has the number 0, as in the code")
 			.Field("Pictures", &InspectorOptions::Pictures).Help("Of meshes, materials, textures, skies, prefabs and scenes, in fields and lists")
+			.Choice("Preview", &InspectorOptions::Preview, { "Ball", "Cube", "Plane", "None" }).Help("The shape for a material that was clicked in the asset browser")
+			.Field("Size of the Preview", &InspectorOptions::PreviewSize, { 6.0f, 40.0f }).Help("In letters")
 			.Hidden("Closed", &InspectorOptions::Closed);
 	}
 }
```

- **`Fill()` runs only if something else is shown.** The object in the studio has the real material too. When you change its roughness, the next frame of the studio shows it, and we do not have to do anything.
- **`Look()` runs in each frame**, because the engine draws only views that somebody has asked for. If the panel is closed, the preview costs nothing.
- **`m_Drawn` is cleared when no material is shown.** The studio holds a pointer to the material, so it would count as loaded for ever.
- **The tooltip goes away** after the first turn. It lies over the ball.

---

## Step 5: A Material Becomes a File

There are three kinds of materials that you can want as a file:

| It is now | After saving |
|---|---|
| In the scene, for example after "Make Unique" | It *is* the file. Everybody in the scene who had it still has it |
| In a model or a prefab | It stays there. The selected entities get the new file |
| In a material file | The same. You get a second file with the same values |

The first line follows from the idea of the chapter. A material of the scene has no other home, so it moves. In the other two cases, the old home still exists, and other scenes use it.

**Update `Editor/src/Core/MaterialEditing.h`:**

```diff
 	Entities FindMaterialUsers(VizEngine::Scene& scene, const std::vector<std::string>& ids);

 	/**
+	 * Writes the material of the first entity into a new file.
+	 * One that belongs to the scene is that file from now on, for everybody who has it. One from another file stays there,
+	 * and those of the entities that have it get a copy.
+	 */
+	bool SaveMaterialAs(VizEngine::Scene& scene, const Entities& entities, const VizEngine::ComponentType& owner, const VizEngine::ComponentField& link, const std::string& path);
+
+	/**
 	 * Materials that the user has chosen by their IDs. All our functions for values work with entities,
 	 * so each material gets one, in a scene that nobody sees.
 	 */
```

**Update `Editor/src/Core/MaterialEditing.cpp`:**

```diff
 		return FindUsers(scene, materials);
 	}

+	bool SaveMaterialAs(VizEngine::Scene& scene, const Entities& entities, const ComponentType& owner, const ComponentField& link, const std::string& path)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const std::shared_ptr<Material> old = GetMaterial(registry, entities.front(), owner, link);
+		if (!old) return false;
+		const bool isInScene = VizEngine::FindMaterialFile(scene, entities.front(), old).empty();
+		const auto saved = isInScene ? old : std::make_shared<Material>(*old);
+		if (!VizEngine::Assets::SaveMaterial(saved, path)) return false;
+		const std::string file = path.substr(path.rfind('/') + 1);
+		saved->Name = file.substr(0, file.rfind('.'));  // As after loading it
+		for (entt::entity entity : entities)
+		{
+			std::shared_ptr<Material>& material = GetMaterial(registry, entity, owner, link);
+			if (material == old) material = saved;
+		}
+		return true;
+	}
+
 	const ComponentType& ChosenMaterials::GetOwner() { return *VizEngine::ComponentRegistry::Find("MeshRenderer"); }

 	const ComponentField& ChosenMaterials::GetLink()
```

`Assets::SaveMaterial()` does most of it since **Chapter 56b**: it writes the file, and remembers that this object belongs to this path. From then on, the scene file contains the path and not the values.

**Update `Tests/src/MaterialEditingTests.cpp`:**

```diff
 	chosen.Update();
 	CHECK(chosen.IsEmpty());
 }
+
+TEST_CASE_FIXTURE(MaterialFixture, "A material of the scene becomes a file for all its users")
+{
+	const entt::entity other = Add("Other", Registry.get<MeshRenderer>(Own).Surface);
+	REQUIRE(SaveMaterialAs(TestScene, { Own }, Owner(), Link(), "assets/mine.material"));
+	CHECK(&Get(Own) == &Get(other));
+	CHECK(Get(Own).Name == "mine");
+	CHECK(DescribeMaterials(TestScene, { other }, Owner(), Link()).Files == Names{ "assets/mine.material" });
+	CHECK(Assets::GetMaterial("assets/mine.material").get() == &Get(Own));
+}
+
+TEST_CASE_FIXTURE(MaterialFixture, "A material of another file stays there, and its copy becomes a file")
+{
+	const auto old = Registry.get<MeshRenderer>(A).Surface;
+	REQUIRE(SaveMaterialAs(TestScene, { A, Own }, Owner(), Link(), "assets/new.material"));
+	CHECK(&Get(A) != old.get());
+	CHECK(&Get(B) == old.get());
+	CHECK(old->Name == "brick");
+	CHECK(Get(Own).Name == "Mine");  // It had another one
+	CHECK(Get(A).Roughness == 0.75f);
+	CHECK(DescribeMaterials(TestScene, { A }, Owner(), Link()).Files == Names{ "assets/new.material" });
+}
```

**Update `Editor/src/Panels/InspectorPanel.h`:**

```diff
 #include "Core/Studio.h"
 #include "Core/Theme.h"
 #include "FieldWidgets.h"
+#include "FilePlace.h"

 #include <VizEngine/Core/FieldFile.h>

...
 		void ChooseTarget(const Selection& selection);
 		void DrawMaterialFiles(VizEngine::Scene& scene, const Theme& theme);
 		void DrawPreview(const std::string& id);
+		void DrawSaveAs(VizEngine::Scene& scene);
+		void SaveAsLater(const VizEngine::ComponentType& owner, const VizEngine::ComponentField& link, const std::string& name);
 		std::vector<std::string> m_Clicked;        // Empty: the selected entities
 		std::vector<std::string> m_LockedMaterials;
 		Selection m_LastSelection;
...
 		std::string m_Drawn;                       // What is in the studio
 		std::shared_ptr<VizEngine::Material> m_DrawnMaterial;
 		std::string m_PreviewFault;
+		std::string m_NewOwner, m_NewLink;         // The field whose material becomes a file
+		FilePlace m_Place;
+		bool m_IsPlaceNew = false;

 		FieldWidgets m_Widgets;
 		Entities m_Shown;             // New in each frame. The first one is the main one
```

**Update `Editor/src/Panels/InspectorPanel.cpp`:**

```diff
 			ImGui::TextDisabled("Nothing is selected");
 		else
 			DrawEntities(scene, theme, changes, editing);
+		DrawSaveAs(m_Materials.IsEmpty() ? scene : m_Materials.GetScene());
 		ImGui::End();

 		if (m_Next)
...
 			if (ImGui::MenuItem("Back to the File", nullptr, false, isChanged))
 				m_Next = [files = info.Files] { for (const std::string& file : files) VizEngine::Assets::RevertMaterials(file); };
 			ImGui::SetItemTooltip("Throw away the values that are not saved");
+			if (ImGui::MenuItem("Save as Material File...", nullptr, false, info.Count == 1 && CanWriteFiles))
+				SaveAsLater(owner, link, info.Name);  // Chapter 72g
 			ImGui::EndPopup();
 		}
 		if (isOpen)
...
 			if (info.Users.size() > 20)
 				ImGui::Text("and %zu more", info.Users.size() - 20);
 			ImGui::EndTooltip();
+		}
+
+		// Chapter 72g
+		const bool canWrite = info.Files.empty() || !info.Fault.empty();  // A material file is one already
+		if (canWrite && info.Count == 1 && CanWriteFiles)
+		{
+			ImGui::SameLine();
+			if (ImGui::Button("Save as File..."))
+				SaveAsLater(owner, link, info.Name);
+			ImGui::SetItemTooltip("A material file that all scenes can use");
 		}

 		// If all users are selected, there is nobody to be different from. But a file can have users in other scenes
...
 				for (const std::string& file : changed) VizEngine::Assets::RevertMaterials(file);
 			ImGui::SetItemTooltip("Throw away the values that are not saved");
 			ImGui::EndDisabled();
-		}
+			ImGui::SameLine();
+		}
+		if (ids.size() == 1 && CanWriteFiles)
+		{
+			if (ImGui::Button("Save as File..."))
+				SaveAsLater(owner, link, info.Name);
+			ImGui::SetItemTooltip("A new material file with these values");
+		}
+		else
+			ImGui::NewLine();

 		if (ImGui::BeginChild("Components"))
 		{
...
 		if (!ImGui::BeginPopup("Shape")) return;
 		for (const auto& [value, name] : { std::pair<int, const char*>{ InspectorOptions::Ball, "Ball" }, { InspectorOptions::Cube, "Cube" }, { InspectorOptions::Plane, "Plane" } })
 			if (ImGui::MenuItem(name, nullptr, Options.Preview == value)) Options.Preview = value;
+		ImGui::EndPopup();
+	}
+
+	void InspectorPanel::SaveAsLater(const ComponentType& owner, const ComponentField& link, const std::string& name)
+	{
+		m_NewOwner = owner.Name;
+		m_NewLink = link.Name;
+		m_Place.Open("assets/materials", name, ".material");
+		m_IsPlaceNew = true;
+	}
+
+	void InspectorPanel::DrawSaveAs(Scene& scene)
+	{
+		if (std::exchange(m_IsPlaceNew, false))
+			ImGui::OpenPopup("Save as Material File");
+		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
+		if (!ImGui::BeginPopupModal("Save as Material File", nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings)) return;
+
+		m_Place.Draw();
+		const bool canSave = m_Place.IsValid() && !m_Place.Exists();
+		ImGui::BeginDisabled(!canSave);
+		const bool isDone = ImGui::Button("Save") || (canSave && ImGui::IsKeyPressed(ImGuiKey_Enter, false));
+		ImGui::EndDisabled();
+		ImGui::SameLine();
+		const bool isCancelled = ImGui::Button("Cancel") || ImGui::IsKeyPressed(ImGuiKey_Escape, false);
+
+		// By name, because a new build of the game can come while the question is open
+		const ComponentType* owner = VizEngine::ComponentRegistry::Find(m_NewOwner);
+		const ComponentField* link = nullptr;
+		for (size_t i = 0; owner && i < owner->Fields.size(); i++)
+			if (owner->Fields[i].Name == m_NewLink) link = &owner->Fields[i];
+		const bool isGone = !link || m_Shown.empty() || !owner->Has(scene.GetRegistry(), m_Shown.front());
+		if (isDone && !isGone && SaveMaterialAs(scene, m_Shown, *owner, *link, m_Place.GetPath()) && !m_Materials.IsEmpty())
+			(m_IsLocked ? m_LockedMaterials : m_Clicked).assign(1, m_Place.GetPath());  // The new one takes the place of the old one here
+		if (isDone || isCancelled || isGone)
+			ImGui::CloseCurrentPopup();
 		ImGui::EndPopup();
 	}

```

`FilePlace` asks for the folder and the name, as for a prefab. `SaveAsLater()` keeps the names of the component and the field, and not pointers to them. While the question is open, you can build your game again, and then the pointers would be old (**Chapter 66e**).

---

## Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

### Check it

1. **Click `facade_brick.material`** in `assets/materials`. The inspector shows it as in the picture above. Change "Roughness", and the ball changes together with every wall that has this brick. Press Ctrl+Z. The value goes back, and the inspector still shows the brick.
2. **Turn the ball** with the mouse, and double-click it to go back. Click it with the right mouse button for another shape:

   | Ball | Cube | Plane |
   |---|---|---|
   | ![Bricks on a ball](../images/72g-ball.png) | ![The same bricks on a cube](../images/72g-cube.png) | ![The same bricks on a plane](../images/72g-plane.png) |

3. **Click a house, and then the brick again.** The inspector follows each click. Then click the lock, and it stays.
4. **Open the list of a texture:**

   ![The open list of the field Base Color Texture. The search field contains brick. Each line has the picture of a texture, its name, and its folder below](../images/72g-picker.png)

5. **Select two materials** with Ctrl. Different values have a dash. Only a color shows the one of the first material (**Chapter 70c**). A new value goes to both:

   ![The inspector shows 2 materials, brick and cobblestones. Roughness and four of the textures have a dash. The preview shows the bricks](../images/72g-several.png)

6. **Save the metal of the street lamp.** Click a lamp in the street until its metal part is selected, and click "Save as File..." below its material. The values are not gray any more. Take the texture of the color away, and choose a yellow. Then click the new file in the browser:

   ![One lamp in the street has golden metal, the others are dark. The inspector shows the material golden lamp, which is used by 1 entity and not saved](../images/72g-file.png)

   The other lamps keep the material of the model. Ctrl+Z gives this lamp its old material back. The new file stays in the folder.
7. **Rename the shown file** with F2. The inspector goes on with the new name.
8. **Look at the options** of the inspector: pictures, the shape, and the size of the preview.

---

## What Does It Cost?

Measured in Release on Linux, with an NVIDIA graphics card, in a window with 1600x900 pixels and without VSync:

| Inspector | One frame |
|---|---|
| Without a preview | 0.93 ms |
| With a preview | 1.11 ms |

The preview is drawn again in each frame, also if nothing has changed. For about 0.2 ms, we do not need to find out if something has.

---

## Limits of the Method

- **Only materials.** A click on a texture or a model does not change the inspector.
- **You cannot make a new material yet.** "Save as File..." needs one that exists.
- **The preview has its own light.** A material that looks right on the ball can still be too dark in your scene. Look at both.
- **No preview on your own model.**
- **For several materials, the preview shows the first one.**
- **The values are the ones of our material.** If a shader has a value that `Material` does not know, you cannot set it here.
- **Undo does not delete a file** from "Save as File...". It only gives the entities their old material back.
- **Not tried on a real Windows.** The code compiles with clang-cl, and passes the tests in Wine.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The third click on the same material does nothing | The selection is compared, and it is the same | Ask the click: `m_HasChosen` |
| Ctrl+Z shows the entity instead of the material | Undo brings back the selection | `IsSame()` compares when somebody has clicked |
| A drag on a number stops after one pixel | The hidden scene is new in each frame | `Set()` returns early for the same IDs |
| Changes are lost after a rename | The old object of the material | `Update()` asks `Assets` again |
| An error in the console, twice per second | `builtin/cube` has no file | `Look()` answers without one |
| Cube and plane have the same picture | Their picture files have the same name | `GetPictureFile()` takes the ID |
| The last line of the list is cut off | The clipper does not know the height of the lines | Give it to `Begin()` |

---

## Milestone

**Chapter 72g Complete — Materials**

At this point, your editor has:

**Material files in the inspector**, one or several, with undo and a lock.

**A preview** on a ball, a cube or a plane, which you can turn.

**Pictures of assets** in all fields and lists.

**"Save as File..."**, which makes a material file from any material.

---

## Exercises

1. **A bright background.** Glass is hard to see in front of a dark one. Add an option for the background of the preview. `Studio::Background` is there already. *Check:* click `glass.material`, and compare both.
2. **Turn it slowly.** Add an option that turns the ball by itself while nobody holds it. It should have the same speed at 30 and at 144 frames per second. *Check:* measure the time for one full turn, with and without VSync.
3. **How much is it used?** The inspector counts the users in the open scene. "Who Uses This?" of **Chapter 72d** knows the files too. Show both numbers. *Check:* `facade_brick.material` has the same number of files as the window of "Who Uses This?".

---

## What's Next

You can change each material that exists. But the project of a new game has none. You have downloaded a brick with a color, a normal map and a roughness, and now you would like to have a material from them, without choosing three textures in three lists.

**Chapter 72h: New Assets** makes new materials, scenes and prefabs in the asset browser.

> **Next:** [Chapter 72h: New Assets](72h_NewAssets.md)

> **Previous:** [Chapter 72f: File Dialog](72f_FileDialog.md)

> **Index:** [Table of Contents](INDEX.md)
