\newpage

# Chapter 56b: Shared Materials

**Chapter 56** loads each mesh and each texture once. A material is still a private copy in every object. In this chapter, materials become assets too: many objects can use the same one, and a material can live in a small file of its own. On the way we settle two questions about textures that we have avoided so far: is this image a color, and where is its top?

---

## Introduction

Put the material of the water bottle on the cube. In `OnCreate()` of `Sandbox/src/SandboxApp.cpp`, add this line at the end of the block `if (bottleModel && ...)`:

```cpp
			registry.get<VizEngine::MeshRenderer>(cubeEntity).Surface = bottleModel->GetMaterialForMesh(0);
```

![A cube with the texture of the water bottle. The mountains and the letters below them stand on their heads](../images/56b-upside-down.png)

It is not the fault of the bottle. The images of a glTF file go to the GPU as they are, and those that `Assets::GetTexture()` loads are flipped. Our own shapes expect the flipped ones. So a material fits either models or shapes, but not both. If materials should be shared, that has to end. Remove the line again.

There are more reasons why a material is not a good asset yet:

- **It is a copy.** Click "Add Cube" three times, and there are four materials with the same wicker. If you want the wicker darker, you have to change four objects.
- **It has no name.** We can write down the ID of a mesh, but for a material there is nothing to write.
- **It is C++ code.** `LoadTextureSet()` puts the marble together, and a line in `OnCreate()` makes it smooth. To try another value for good, you have to build the program.

**This chapter's solution**: an object has a **pointer to its material**, and `Assets` finds materials by ID, as it does with meshes. A material file holds the values and the IDs of the textures. The panel gets two buttons, "Make Unique" and "Save".

---

## What We're Building

| Class / File | Description |
|---|---|
| **TextureUse**, **Texture::LoadFile()** | Whether an image is color or data. Loads an image without flipping it. |
| **Mesh** update | The shapes use the same orientation as glTF. |
| **MeshRenderer** update | A pointer to a material instead of a copy. |
| **Model** update | Its materials are shared, and it keeps color and data textures apart. |
| **MaterialFile** | Reads and writes a `.material` file. |
| **Assets** update | `GetMaterial()` and `SaveMaterial()`. |
| **assets/materials/** | Seven files that replace code in the Sandbox, and give the scene a new look. |
| **SandboxApp** update | Shows who shares a material. "Make Unique" and "Save". |
| **MaterialFileTests.cpp** | Four tests for the files. |

---

## Background

### Shared or your own?

```mermaid
flowchart LR
    A["brick.material"] --> M[Material]
    M --> C1[Cube]
    M --> C2[Cube 2]
    M -. "Make Unique" .-> U[Copy]
    U --> C3[Cube 3]
```

A pointer changes what an edit means. Before, you changed an object. Now you change a material, and every object that uses it changes too. Usually that is what you want: one place for the bricks, and a hundred walls follow.

Sometimes it is not what you want. Then the object needs a material of its own first. That is a copy, made on purpose, and it has no ID until you save it. Other engines have the same two steps.

### Color or data

In **Chapter 37** we learned that a color texture holds gamma-encoded values, and that the lighting needs linear ones. We decode them in the shader with `pow(texColor, vec3(2.2))`, and a note said that this is not exact. Here is why.

When a pixel covers several texels, the GPU averages them before the shader sees the result. The mipmaps are averages too. Take a white and a black texel, half and half. Such a surface sends back half of the light:

| | Average | Light |
|---|---|---|
| Average the stored values, then decode | 127 | 127 / 255 to the power of 2.2 = **0.22** |
| Decode, then average | 0.5, stored as 188 | **0.5** |

The first row is what our shader does: `pow` comes too late. A pattern of thin bright lines becomes too dark as soon as the lines are smaller than a pixel.

The GPU can do it in the right order, if it knows that the texture is a color. The formats `GL_SRGB8` and `GL_SRGB8_ALPHA8` say so. The GPU then decodes each texel, filters after that, and gives linear values to the shader. The alpha channel is not decoded, because opacity is not a color.

This must not happen to a normal map or to a roughness map. Those are numbers, not colors, and decoding would change them. The image file does not tell us what it contains. But the material does: whatever is in the slot for the base color or for the emission is a color, and the rest is data.

### Where is the top of an image?

An image file begins with its top row. OpenGL puts the first row that it gets at V = 0. So without a flip, V = 0 is the top of the image, and V grows downwards. glTF is made for this.

In **Chapter 11** we wanted V to grow upwards, and flipped each image while loading it. Both rules work, as long as image and mesh use the same one. We now take the rule of glTF for everything, because we can change our four shapes, but not the models of other people.

### A file for a material

This is the whole glass pane:

```json
{
  "baseColor": [0.35, 0.75, 0.8, 0.17],
  "roughness": 0.06
}
```

What is not in the file keeps its default from `Material`. A texture is written as its ID. The file is JSON, like the settings of **Chapter 55b**, and people will edit it by hand, so we check it with the same care.

---

## Step 1: Color or Data

**Update `VizEngine/src/VizEngine/OpenGL/Texture.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/Texture.h
 // Chapter 54: Debug and Release Builds — SetName added.
 // Chapter 55: Projects and Paths — paths begin with resources/ or assets/.
+// Chapter 56b: Shared Materials — TextureUse and LoadFile added.

 #pragma once

...

 namespace VizEngine
 {
+    /**
+     * What the pixels are (Chapter 56b). Colors are stored in sRGB, and the GPU turns them into
+     * linear values when a shader reads them. Data, such as normals or roughness, stays as it is.
+     */
+    enum class TextureUse { Data, Color };
+
     class VizEngine_API Texture
     {
     public:
-        // Load from file
+        // Load from file. Flips the image and never decodes sRGB, so it does not fit into a Material.
+        // Assets::GetTexture() does (Chapter 56b)
         Texture(const std::string& path);

         // Create from raw pixel data (for embedded textures in glTF)
-        Texture(const unsigned char* data, int width, int height, int channels = 4);
+        Texture(const unsigned char* data, int width, int height, int channels = 4,
+            TextureUse use = TextureUse::Data);
+
+        /**
+         * Load an image as glTF wants it: the first row of the file is at V = 0 (Chapter 56b).
+         * @return nullptr if the file cannot be loaded
+         */
+        static std::shared_ptr<Texture> LoadFile(const std::string& path, TextureUse use);

         /**
          * Create an empty texture for use as a framebuffer attachment.
```

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
         SetName(path);
     }

-    Texture::Texture(const unsigned char* data, int width, int height, int channels)
+    Texture::Texture(const unsigned char* data, int width, int height, int channels, TextureUse use)
         : m_texture(0), m_FilePath("embedded"),
           m_Width(width), m_Height(height), m_BPP(channels)
     {
...
         glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT);
         glTexParameterf(GL_TEXTURE_2D, GL_TEXTURE_MAX_ANISOTROPY, 8.0f);

-        // Determine format based on channels
-        GLenum internalFormat = GL_RGBA8;
+        // Determine format based on channels. OpenGL knows sRGB only for three or four of them
+        const bool isColor = use == TextureUse::Color;
+        GLenum internalFormat = isColor ? GL_SRGB8_ALPHA8 : GL_RGBA8;
         GLenum dataFormat = GL_RGBA;

         if (channels == 3)
         {
-            internalFormat = GL_RGB8;
+            internalFormat = isColor ? GL_SRGB8 : GL_RGB8;
             dataFormat = GL_RGB;
         }
         else if (channels == 2)
...
         VP_CORE_INFO("Empty texture created: ID={}, Size={}x{}", m_texture, m_Width, m_Height);
     }

+    std::shared_ptr<Texture> Texture::LoadFile(const std::string& path, TextureUse use)
+    {
+        const std::string file = Paths::ToUtf8(Paths::Resolve(path));
+        int width = 0, height = 0, channels = 0;
+        unsigned char* pixels = stbi_load(file.c_str(), &width, &height, &channels, 4);
+        if (!pixels)
+        {
+            VP_CORE_ERROR("Failed to load texture: {} ({})", path, file);
+            return nullptr;
+        }
+
+        auto texture = std::make_shared<Texture>(pixels, width, height, 4, use);
+        stbi_image_free(pixels);
+        texture->SetName(path);
+        return texture;
+    }
+
     std::shared_ptr<Texture> Texture::LoadHDR(const std::string& filepath)
     {
         int width = 0, height = 0, channels = 0;
```

**`Data` is the default**, because it means "do nothing". A caller that says nothing gets the same texture as before.

**`LoadFile()` returns `nullptr`** if there is no image. The constructor cannot do that: it always gives you an object, and you have to look at its ID to see that something went wrong.

**The constructor `Texture(path)` stays as it was.** The chapters before use it, and there it is right. But its images are flipped and not decoded, so they do not belong in a material any more.

Now the shaders must stop decoding, or each color would be decoded twice.

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
     vec3 albedo = u_Albedo * v_Color;
     if (u_UseAlbedoTexture)
     {
-        vec3 texColor = texture(u_AlbedoTexture, v_TexCoords).rgb;
-        // sRGB decode: color textures are stored gamma-encoded, but lighting needs linear values
-        albedo *= pow(texColor, vec3(2.2));
+        // Linear already: the GPU decodes sRGB textures (Chapter 56b)
+        albedo *= texture(u_AlbedoTexture, v_TexCoords).rgb;
     }

     // Metallic-roughness: glTF packs roughness in G and metalness in B, each a multiplier on the scalar factor
...
     if (u_UseAOTexture)
         ao *= texture(u_AOTexture, v_TexCoords).r;

-    // Emissive: the map is a color, so it is decoded like the albedo. The factor is linear already
+    // Emissive: the map is a color, so it is decoded like the albedo
     vec3 emissive = u_EmissiveFactor;
     if (u_UseEmissiveTexture)
-        emissive *= pow(texture(u_EmissiveTexture, v_TexCoords).rgb, vec3(2.2));
+        emissive *= texture(u_EmissiveTexture, v_TexCoords).rgb;

     // Chapter 47: the lighting itself is shared with the deferred path
     Surface surface;
```

**Update `VizEngine/src/resources/shaders/gbuffer.shader`:**

```diff

     vec3 albedo = u_Albedo * v_Color;
     if (u_UseAlbedoTexture)
-        albedo *= pow(texture(u_AlbedoTexture, v_TexCoords).rgb, vec3(2.2));
+        albedo *= texture(u_AlbedoTexture, v_TexCoords).rgb;  // The GPU decodes sRGB (Chapter 56b)

     float metallic = u_Metallic;
     float roughness = u_Roughness;
...

     vec3 emissive = u_EmissiveFactor;
     if (u_UseEmissiveTexture)
-        emissive *= pow(texture(u_EmissiveTexture, v_TexCoords).rgb, vec3(2.2));
+        emissive *= texture(u_EmissiveTexture, v_TexCoords).rgb;

     // 8 bits are too few for dark linear colors. Gamma encoding spends more of them there
     AlbedoOut = vec4(pow(albedo, vec3(1.0 / 2.2)), 1.0);
```

One `pow` remains at the end of `gbuffer.shader`. It has nothing to do with the texture. It encodes the finished albedo, because the G-buffer has only 8 bits for it (**Chapter 47**).

---

## Step 2: One Orientation

**Update `VizEngine/src/VizEngine/Core/Mesh.cpp`:**

```diff
             glm::vec3 b = glm::cross(n, t);
             float handedness = glm::dot(b, v.Bitangent) < 0.0f ? -1.0f : 1.0f;
             v.Bitangent = b * handedness;
+
+            // Our shapes count V from the bottom of the image, glTF from the top. Turn it around, so that
+            // a material fits both (Chapter 56b). The tangents stay: they point the same way on the surface
+            v.TexCoords.y = 1.0f - v.TexCoords.y;
         }
     }

```

All four shapes end in `ComputeTangents()`, so one line is enough. It stands at the end of the last loop, and that is important. The function has calculated the tangents from the old values, where V grows upwards. The bitangent must point to the top of the image, because that is what the green channel of a normal map means (**Chapter 34**). If we turned V around first, all bumps would look like dents.

The two changes cancel each other: the image is not flipped any more, and V runs the other way. So the picture stays the same, except for a little rounding in single pixels.

---

## Step 3: A Pointer in the Object

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Components.h
 // Chapter 52: Core Components — the parts that SceneObject was made of, and the lens of a camera.
 // Chapter 53: Systems Architecture — Hierarchy, and the results of the world transform system.
+// Chapter 56b: Shared Materials — many entities can use one material.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.

 #pragma once
...
 	// Draws a mesh at the Transform of the entity
 	struct MeshRenderer
 	{
-		std::shared_ptr<Mesh> MeshPtr;  // Shared - many entities can use the same mesh
-		Material Surface = {};          // A copy of its own, so a change affects only this entity
+		// Both are shared. A change of the material affects every entity that uses it (Chapter 56b)
+		std::shared_ptr<Mesh> MeshPtr;
+		std::shared_ptr<Material> Surface = std::make_shared<Material>();  // Never nullptr
 	};

 	// Draws the mesh of the MeshRenderer once per matrix in the buffer (Chapter 35).
```

A new object gets a new material with default values, all for itself. So `Surface` is not `nullptr`, and the renderer does not have to check. Do not set it to `nullptr` yourself.

The passes only read the material. In all of them, a dot becomes an arrow, or a reference takes `*object.Surface`:

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.cpp`:**

```diff
 			m_ShadowDepthShader->SetMatrix4fv("u_Model", model);

 			// Depth is all or nothing, so a blended surface casts a shadow from half opacity on (Chapter 42c)
-			object.Surface.BindAlpha(*m_ShadowDepthShader);
-			if (object.Surface.IsTransparent())
+			object.Surface->BindAlpha(*m_ShadowDepthShader);
+			if (object.Surface->IsTransparent())
 				m_ShadowDepthShader->SetFloat("u_AlphaCutoff", 0.5f);

 			object.MeshPtr->Bind();
```

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.cpp`:**

```diff
 		for (auto [entity, world, object] :
 			scene.GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
-			if (!object.MeshPtr || object.Surface.IsTransparent()) continue;
+			if (!object.MeshPtr || object.Surface->IsTransparent()) continue;

 			const glm::mat4& model = world.Matrix;
 			m_Shader->SetMatrix4fv("u_Model", model);
 			m_Shader->SetMatrix3fv("u_NormalMatrix", glm::transpose(glm::inverse(glm::mat3(model))));

-			m_Shader->SetBool("u_UseNormalMap", object.Surface.NormalTexture != nullptr);
-			if (object.Surface.NormalTexture)
-				object.Surface.NormalTexture->Bind(TextureSlots::Normal);
+			m_Shader->SetBool("u_UseNormalMap", object.Surface->NormalTexture != nullptr);
+			if (object.Surface->NormalTexture)
+				object.Surface->NormalTexture->Bind(TextureSlots::Normal);

 			// The main pass draws the same fragments and faces (Chapter 42c)
-			object.Surface.BindAlpha(*m_Shader);
-			object.Surface.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
+			object.Surface->BindAlpha(*m_Shader);
+			object.Surface->DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();

 			object.MeshPtr->Bind();
 			renderer.Draw(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(), *m_Shader);
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff
 		for (auto [entity, world, object] :
 			data.ScenePtr->GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
-			if (object.MeshPtr && !object.Surface.IsTransparent())
+			if (object.MeshPtr && !object.Surface->IsTransparent())
 				RenderSingleObject(world.Matrix, object, data);
 		}
 		data.RendererPtr->DisableFaceCulling();  // RenderSingleObject() may leave it on (Chapter 42c)
...
 		for (auto [entity, world, object] :
 			registry.view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
-			if (object.MeshPtr && object.Surface.IsTransparent())
+			if (object.MeshPtr && object.Surface->IsTransparent())
 				transparentObjects.push_back(entity);
 		}

...
 	void ForwardRenderPath::RenderSingleObject(const glm::mat4& model, const MeshRenderer& object,
 		const RenderPassData& data)
 	{
-		const Material& surface = object.Surface;
+		const Material& surface = *object.Surface;
 		auto& material = *data.Material;
 		auto shader = material.GetShader();
 		auto& renderer = *data.RendererPtr;
...
 			shader.SetVec3("u_DirLightColor", glm::vec3(0.0f));
 		}

-		shader.SetVec3("u_ObjectColor", glm::vec3(object.Surface.BaseColor));
+		shader.SetVec3("u_ObjectColor", glm::vec3(object.Surface->BaseColor));
 		UploadAmbientOcclusion(shader);

 		object.MeshPtr->Bind();
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff
 		for (auto [entity, world, object] :
 			scene.GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
-			const Material& material = object.Surface;
+			const Material& material = *object.Surface;
 			if (!object.MeshPtr || material.IsTransparent()) continue;

 			// Same limits as PBRMaterial
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff

 		const glm::mat4 model = registry.get<WorldTransform>(m_SelectedObject).Matrix;
 		const auto& mesh = registry.get<MeshRenderer>(m_SelectedObject).MeshPtr;
-		const Material& surface = registry.get<MeshRenderer>(m_SelectedObject).Surface;
+		const Material& surface = *registry.get<MeshRenderer>(m_SelectedObject).Surface;
 		if (!mesh) return;

 		// The same faces and fragments as in the main pass (Chapter 42c)
```

Do not build yet. The engine is complete at the end of Step 6, and the Sandbox at the end of Step 7.

---

## Step 4: The Materials of a Model

**Update `VizEngine/src/VizEngine/Core/Model.h`:**

```diff
 // Chapter 53: Systems Architecture — nodes: which mesh belongs where.
 // Chapter 55: Projects and Paths — paths begin with assets/.
 // Chapter 56: Asset Manager — names of the parts, list of the textures, number of users.
+// Chapter 56b: Shared Materials — the materials are shared, textures know color and data.

 #pragma once

...
         const std::vector<std::shared_ptr<Mesh>>& GetMeshes() const { return m_Meshes; }
         size_t GetMeshCount() const { return m_Meshes.size(); }

-        // Materials
-        const std::vector<Material>& GetMaterials() const { return m_Materials; }
-        const Material& GetMaterialForMesh(size_t meshIndex) const;
+        // Materials, by their number in the file. One more at the end is for meshes without a material (Chapter 56b)
+        const std::vector<std::shared_ptr<Material>>& GetMaterials() const { return m_Materials; }
+
+        // The material of a mesh. Whoever changes it changes it for everybody (Chapter 56b)
+        const std::shared_ptr<Material>& GetMaterialForMesh(size_t meshIndex) const;

         // Nodes (Chapter 53)
         const std::vector<Node>& GetNodes() const { return m_Nodes; }

         // By their number in the file. nullptr if no material uses it, or if it could not be loaded (Chapter 56)
-        const std::vector<std::shared_ptr<Texture>>& GetTextures() const { return m_Textures; }
+        // An image that is used as color and as data is loaded twice (Chapter 56b)
+        const std::vector<std::shared_ptr<Texture>>& GetTextures(TextureUse use) const
+        {
+            return use == TextureUse::Color ? m_ColorTextures : m_DataTextures;
+        }

         // The second half of an asset ID (Chapter 56). "mesh/2" is mesh 2 of the file. A mesh with
         // several materials becomes several of ours: "mesh/2", "mesh/2/1", "mesh/2/2"
         const std::string& GetMeshPart(size_t meshIndex) const { return m_MeshParts[meshIndex]; }

-        // How many pointers to the meshes and textures exist outside of this model (Chapter 56)
+        // How many pointers to the meshes, materials and textures exist outside of this model (Chapter 56)
         long CountPartUsers() const;

         const std::string& GetName() const { return m_Name; }
...

         std::vector<std::shared_ptr<Mesh>> m_Meshes;
         std::vector<std::string>           m_MeshParts;  // One for each mesh
-        std::vector<Material>              m_Materials;
-        std::vector<std::shared_ptr<Texture>> m_Textures;
+        std::vector<std::shared_ptr<Material>> m_Materials;
+        std::vector<std::shared_ptr<Texture>> m_ColorTextures;
+        std::vector<std::shared_ptr<Texture>> m_DataTextures;
         std::vector<size_t>                m_MeshMaterialIndices;
         std::vector<Node>                  m_Nodes;

-        static Material s_DefaultMaterial;
-
         class ModelLoader;
     };

```

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
     //==========================================================================
     // Materials
     //==========================================================================
-    Material Model::s_DefaultMaterial = Material(glm::vec4(0.8f, 0.8f, 0.8f, 1.0f));
-
-    const Material& Model::GetMaterialForMesh(size_t meshIndex) const
+    const std::shared_ptr<Material>& Model::GetMaterialForMesh(size_t meshIndex) const
     {
         if (meshIndex < m_MeshMaterialIndices.size())
-        {
-            size_t matIdx = m_MeshMaterialIndices[meshIndex];
-            if (matIdx < m_Materials.size())
-                return m_Materials[matIdx];
-        }
-        return s_DefaultMaterial;
+            return m_Materials[m_MeshMaterialIndices[meshIndex]];
+        return m_Materials.back();
     }

     long Model::CountPartUsers() const
...
         long users = 0;
         for (const auto& mesh : m_Meshes)
             users += mesh.use_count() - 1;
-        for (const auto& texture : m_Textures)
-            users += texture ? texture.use_count() - 1 : 0;
+        for (const auto* textures : { &m_ColorTextures, &m_DataTextures })
+        {
+            for (const auto& texture : *textures)
+                users += texture ? texture.use_count() - 1 : 0;
+        }

-        // Our own materials use the textures too
-        for (const Material& material : m_Materials)
+        for (const auto& material : m_Materials)
         {
-            for (const auto* texture : { &material.BaseColorTexture, &material.MetallicRoughnessTexture,
-                &material.NormalTexture, &material.OcclusionTexture, &material.EmissiveTexture })
+            users += material.use_count() - 1;
+
+            // Our own materials use the textures too
+            for (const auto* texture : { &material->BaseColorTexture, &material->MetallicRoughnessTexture,
+                &material->NormalTexture, &material->OcclusionTexture, &material->EmissiveTexture })
             {
                 if (*texture) users--;
             }
...
                          std::vector<unsigned int>& indices);

         std::shared_ptr<Texture> LoadTexture(const tinygltf::Model& gltfModel,
-                                             int textureIndex);
+                                             int textureIndex, TextureUse use);

         Model*      m_Model;
         std::string m_FilePath;  // Names the textures inside a .glb file (Chapter 54)
...

             // Base color texture
             if (pbr.baseColorTexture.index >= 0)
-                material.BaseColorTexture = LoadTexture(gltfModel, pbr.baseColorTexture.index);
+                material.BaseColorTexture = LoadTexture(gltfModel, pbr.baseColorTexture.index, TextureUse::Color);

             // Metallic-roughness texture
             if (pbr.metallicRoughnessTexture.index >= 0)
-                material.MetallicRoughnessTexture = LoadTexture(gltfModel, pbr.metallicRoughnessTexture.index);
+                material.MetallicRoughnessTexture = LoadTexture(gltfModel, pbr.metallicRoughnessTexture.index, TextureUse::Data);

             // Normal texture
             if (gltfMat.normalTexture.index >= 0)
-                material.NormalTexture = LoadTexture(gltfModel, gltfMat.normalTexture.index);
+                material.NormalTexture = LoadTexture(gltfModel, gltfMat.normalTexture.index, TextureUse::Data);

             // Occlusion texture
             if (gltfMat.occlusionTexture.index >= 0)
-                material.OcclusionTexture = LoadTexture(gltfModel, gltfMat.occlusionTexture.index);
+                material.OcclusionTexture = LoadTexture(gltfModel, gltfMat.occlusionTexture.index, TextureUse::Data);

             // Emissive texture and color
             if (gltfMat.emissiveTexture.index >= 0)
-                material.EmissiveTexture = LoadTexture(gltfModel, gltfMat.emissiveTexture.index);
+                material.EmissiveTexture = LoadTexture(gltfModel, gltfMat.emissiveTexture.index, TextureUse::Color);
             material.EmissiveFactor = glm::vec3(
                 static_cast<float>(gltfMat.emissiveFactor[0]),
                 static_cast<float>(gltfMat.emissiveFactor[1]),
...

             material.DoubleSided = gltfMat.doubleSided;

-            m_Model->m_Materials.push_back(std::move(material));
+            m_Model->m_Materials.push_back(std::make_shared<Material>(std::move(material)));
         }

-        // Always have at least one material, so GetMaterials() is never empty.
-        if (m_Model->m_Materials.empty())
-            m_Model->m_Materials.push_back(Model::s_DefaultMaterial);
+        // For meshes without a material. Each model has its own, so a change does not reach the other models
+        m_Model->m_Materials.push_back(std::make_shared<Material>(glm::vec4(0.8f, 0.8f, 0.8f, 1.0f)));
     }

     std::shared_ptr<Texture> Model::ModelLoader::LoadTexture(
-        const tinygltf::Model& gltfModel, int textureIndex)
+        const tinygltf::Model& gltfModel, int textureIndex, TextureUse use)
     {
         if (textureIndex < 0 ||
             textureIndex >= static_cast<int>(gltfModel.textures.size()))
             return nullptr;

         // Several materials can use the same texture
-        m_Model->m_Textures.resize(gltfModel.textures.size());
-        if (m_Model->m_Textures[textureIndex])
-            return m_Model->m_Textures[textureIndex];
+        auto& textures = use == TextureUse::Color ? m_Model->m_ColorTextures : m_Model->m_DataTextures;
+        textures.resize(gltfModel.textures.size());
+        if (textures[textureIndex])
+            return textures[textureIndex];

         const auto& texture = gltfModel.textures[textureIndex];

...
                 image.image.data(),
                 image.width,
                 image.height,
-                image.component
+                image.component,
+                use
             );
             VP_CORE_TRACE("Loaded glTF texture: {}x{}", image.width, image.height);
         }
...
             unsigned char* pixels = stbi_load(fullPath.c_str(), &width, &height, &channels, 4);
             if (pixels)
             {
-                tex = std::make_shared<Texture>(pixels, width, height, 4);
+                tex = std::make_shared<Texture>(pixels, width, height, 4, use);
                 stbi_image_free(pixels);
                 VP_CORE_TRACE("Loaded external texture: {}", image.uri);
             }
...
         if (tex)
         {
             tex->SetName(image.uri.empty() ? m_FilePath + ", texture " + std::to_string(textureIndex) : image.uri);
-            m_Model->m_Textures[textureIndex] = tex;
+            textures[textureIndex] = tex;
         }

         return tex;
...
                     name += "/" + std::to_string(part);
                 m_Model->m_MeshParts.push_back(name);

-                // SIZE_MAX is never a valid index, so GetMaterialForMesh returns the default material
-                size_t materialIndex = SIZE_MAX;
+                size_t materialIndex = m_Model->m_Materials.size() - 1;  // The one for meshes without a material
                 if (primitive.material >= 0)
                 {
                     size_t matIdx = static_cast<size_t>(primitive.material);
```

**Meshes without a material** used one static material until now, the same for all models. As long as everybody got a copy, that was fine. With pointers, a new color for a mesh of one model would appear on the meshes of all the others. So each model gets its own, at the end of its list. The list is never empty, and every mesh has a valid number. That makes `GetMaterialForMesh()` shorter.

It also gives this material an ID. If a file has two materials, they are `#material/0` and `#material/1`, and the extra one is `#material/2`.

**The textures are in two lists now**, one for each use. In three of the Khronos samples, one image is used both as a color and as data. It needs two textures, because one texture has only one format. Both have the same ID. That is no problem, because whoever asks knows what the texture is for.

**`CountPartUsers()` counts the materials too.** An object with the material of the duck needs the duck model, even if its mesh is a cube.

---

## Step 5: Material Files

**Create `VizEngine/src/VizEngine/Core/MaterialFile.h`:**

```cpp
// VizEngine/src/VizEngine/Core/MaterialFile.h
// Chapter 56b: Shared Materials — a material as a small JSON file.
// Most code asks Assets for a material. These functions are the part that knows the file.

#pragma once

#include "VizEngine/Core.h"
#include <filesystem>

namespace VizEngine
{
	struct Material;

	/**
	 * Read a file. A value that is missing or makes no sense keeps its default, and the log says why.
	 * @return False if there is no such file, or if it is not valid JSON. Then the material is unchanged
	 */
	VizEngine_API bool LoadMaterial(const std::filesystem::path& file, Material& material);

	/**
	 * Write a file, and its folder if necessary. Textures are saved as their asset IDs.
	 * @return False if that is not possible
	 */
	VizEngine_API bool SaveMaterial(const std::filesystem::path& file, const Material& material);
}
```

**Create `VizEngine/src/VizEngine/Core/MaterialFile.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/MaterialFile.cpp

#include "MaterialFile.h"
#include "Assets.h"
#include "Material.h"
#include "Paths.h"
#include "VizEngine/Log.h"

#include "json.hpp"  // Comes with tinygltf

#include <algorithm>
#include <fstream>
#include <iterator>
#include <limits>

namespace fs = std::filesystem;

namespace VizEngine
{
	// Keeps the order of the entries. With float instead of double, 0.3 is written as 0.3 and not as 0.30000001192092896
	using json = nlohmann::basic_json<nlohmann::ordered_map, std::vector, std::string, bool, int64_t, uint64_t, float>;

	// The words in the file, in the order of the enum
	static const char* const s_AlphaNames[] = { "Opaque", "Mask", "Blend" };

	// Reads the entries of one file. As in Settings.cpp, each function changes the value only if the entry makes sense
	struct MaterialReader
	{
		const json& Root;
		const std::string& File;

		void Warn(const char* key, const json& entry, const std::string& expected) const
		{
			VP_CORE_WARN("{}: \"{}\" must be {}, not {}", File, key, expected, entry.dump());
		}

		// One number, or a list of `count` numbers
		void Read(const char* key, float* values, size_t count, float max = 1.0f) const
		{
			const auto entry = Root.find(key);
			if (entry == Root.end()) return;

			const json list = count == 1 ? json::array({ *entry }) : *entry;
			if (!list.is_array() || list.size() != count ||
				!std::all_of(list.begin(), list.end(), [](const json& number) { return number.is_number(); }))
			{
				Warn(key, *entry, count == 1 ? "a number" : "a list of " + std::to_string(count) + " numbers");
				return;
			}

			for (size_t i = 0; i < count; i++)
			{
				const float number = list[i].get<float>();
				values[i] = std::clamp(number, 0.0f, max);
				if (values[i] != number)
					VP_CORE_WARN("{}: \"{}\" has the value {}, the nearest possible one is {}", File, key, number, values[i]);
			}
		}

		void Read(const char* key, bool& value) const
		{
			const auto entry = Root.find(key);
			if (entry == Root.end()) return;

			if (entry->is_boolean())
				value = entry->get<bool>();
			else
				Warn(key, *entry, "true or false");
		}

		void Read(const char* key, Material::AlphaMode& value) const
		{
			const auto entry = Root.find(key);
			if (entry == Root.end()) return;

			const auto name = std::find(std::begin(s_AlphaNames), std::end(s_AlphaNames), *entry);
			if (name != std::end(s_AlphaNames))
				value = static_cast<Material::AlphaMode>(name - std::begin(s_AlphaNames));
			else
				Warn(key, *entry, "\"Opaque\", \"Mask\" or \"Blend\"");
		}

		void Read(const char* key, std::shared_ptr<Texture>& texture, TextureUse use) const
		{
			const auto entry = Root.find(key);
			if (entry == Root.end()) return;

			if (entry->is_string())
				texture = Assets::GetTexture(entry->get<std::string>(), use);
			else
				Warn(key, *entry, "the ID of a texture");
		}
	};

	bool LoadMaterial(const fs::path& file, Material& material)
	{
		const std::string name = Paths::ToUtf8(file.filename());
		std::ifstream stream(file);
		const json root = json::parse(stream, nullptr, false);  // false: no exception (Chapter 55)
		if (!root.is_object())
		{
			VP_CORE_ERROR("{} is missing or not a valid JSON object", Paths::ToUtf8(file));
			return false;
		}

		material.Name = Paths::ToUtf8(file.stem());

		const MaterialReader reader{ root, name };
		reader.Read("baseColor", &material.BaseColor.x, 4);
		reader.Read("metallic", &material.Metallic, 1);
		reader.Read("roughness", &material.Roughness, 1);
		reader.Read("ao", &material.AO, 1);
		reader.Read("emissive", &material.EmissiveFactor.x, 3, std::numeric_limits<float>::max());
		reader.Read("alphaMode", material.Alpha);
		reader.Read("alphaCutoff", &material.AlphaCutoff, 1);
		reader.Read("doubleSided", material.DoubleSided);

		reader.Read("baseColorTexture", material.BaseColorTexture, TextureUse::Color);
		reader.Read("metallicRoughnessTexture", material.MetallicRoughnessTexture, TextureUse::Data);
		reader.Read("normalTexture", material.NormalTexture, TextureUse::Data);
		reader.Read("occlusionTexture", material.OcclusionTexture, TextureUse::Data);
		reader.Read("emissiveTexture", material.EmissiveTexture, TextureUse::Color);
		return true;
	}

	static void WriteTexture(json& root, const char* key, const std::shared_ptr<Texture>& texture)
	{
		if (!texture) return;

		const std::string id = Assets::FindID(texture);
		if (!id.empty())
			root[key] = id;
		else
			VP_CORE_WARN("The texture for \"{}\" does not come from Assets, so it cannot be saved", key);
	}

	bool SaveMaterial(const fs::path& file, const Material& material)
	{
		const glm::vec4& color = material.BaseColor;
		const glm::vec3& emissive = material.EmissiveFactor;

		json root;
		root["baseColor"] = { color.r, color.g, color.b, color.a };
		root["metallic"] = material.Metallic;
		root["roughness"] = material.Roughness;
		root["ao"] = material.AO;
		root["emissive"] = { emissive.r, emissive.g, emissive.b };
		root["alphaMode"] = s_AlphaNames[static_cast<int>(material.Alpha)];
		root["alphaCutoff"] = material.AlphaCutoff;
		root["doubleSided"] = material.DoubleSided;

		WriteTexture(root, "baseColorTexture", material.BaseColorTexture);
		WriteTexture(root, "metallicRoughnessTexture", material.MetallicRoughnessTexture);
		WriteTexture(root, "normalTexture", material.NormalTexture);
		WriteTexture(root, "occlusionTexture", material.OcclusionTexture);
		WriteTexture(root, "emissiveTexture", material.EmissiveTexture);

		// First into a second file: if this fails halfway, the old one is still there (Chapter 55b)
		std::error_code error;
		fs::create_directories(file.parent_path(), error);
		fs::path temporary = file;
		temporary += ".tmp";
		std::ofstream stream(temporary);
		stream << root.dump(2) << '\n';
		stream.close();

		if (stream)
			fs::rename(temporary, file, error);
		if (!stream || error)
		{
			VP_CORE_ERROR("Cannot save the material to {}", Paths::ToUtf8(file));
			return false;
		}
		return true;
	}
}
```

**`basic_json` with `float`.** The usual JSON types store numbers as `double`. If you write the `float` 0.6 into one, the file contains `0.6000000238418579`, because that is what the `float` really is. With `float` as the type for numbers, the library writes the shortest text that gives the same `float` again. People read these files, so 0.6 should be 0.6.

**`MaterialReader`** has one function for each kind of value, as in **Chapter 55b**. All of them follow the same rule: if the entry is missing, do nothing. If it makes no sense, write a warning with the file and the key, and do nothing. If a number is only too large, take the nearest possible one.

**A list is read as a whole.** `"baseColor": [1, 0]` does not change red and green and leave the rest. It is a mistake, and the color keeps its default.

**The type of the slot decides about the texture.** `LoadMaterial()` asks for `TextureUse::Color` in two places and for `Data` in three. Nobody has to write it into the file, so nobody can write it wrong.

**`SaveMaterial()`** writes all values, also those that are the default. The file then says the same thing if we ever change a default. It writes into a second file first and renames it at the end, as we did with the settings.

### Tests

**Create `Tests/src/MaterialFileTests.cpp`:**

```cpp
// Tests/src/MaterialFileTests.cpp
// Chapter 56b: Shared Materials — a material survives the way through its file, also through a bad one.
// Textures need OpenGL, so the materials here have none.

#include <doctest.h>

#include <VizEngine/Core/Material.h>
#include <VizEngine/Core/MaterialFile.h>

#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>

namespace fs = std::filesystem;
using namespace VizEngine;

// A material file in a folder of its own. The folder is deleted at the end of each test
struct MaterialTestFile
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheMaterialTests";
	fs::path File = Folder / "Copper.material";

	MaterialTestFile() { fs::remove_all(Folder); }
	~MaterialTestFile() { fs::remove_all(Folder); }

	Material Load(const std::string& text)
	{
		fs::create_directories(Folder);
		std::ofstream(File) << text;
		Material material;
		CHECK(LoadMaterial(File, material));
		return material;
	}
};

TEST_CASE("A material survives the way through the file")
{
	MaterialTestFile test;
	Material material(glm::vec4(0.1f, 0.2f, 0.3f, 0.4f), 0.6f, 0.7f);
	material.AO = 0.8f;
	material.EmissiveFactor = glm::vec3(2.0f, 0.5f, 30.0f);
	material.Alpha = Material::AlphaMode::Mask;
	material.AlphaCutoff = 0.9f;
	material.DoubleSided = true;
	REQUIRE(SaveMaterial(test.File, material));  // Creates the folder

	Material loaded;
	REQUIRE(LoadMaterial(test.File, loaded));
	CHECK(loaded.Name == "Copper");
	CHECK(loaded.BaseColor == material.BaseColor);
	CHECK(loaded.Metallic == 0.6f);
	CHECK(loaded.Roughness == 0.7f);
	CHECK(loaded.AO == 0.8f);
	CHECK(loaded.EmissiveFactor == material.EmissiveFactor);
	CHECK(loaded.Alpha == Material::AlphaMode::Mask);
	CHECK(loaded.AlphaCutoff == 0.9f);
	CHECK(loaded.DoubleSided);

	// People read these files, so 0.6 must not become 0.6000000238418579
	std::ifstream stream(test.File);
	const std::string text(std::istreambuf_iterator<char>(stream), {});
	CHECK(text.find("\"metallic\": 0.6,") != std::string::npos);
}

TEST_CASE("What is missing in a material file keeps its default")
{
	MaterialTestFile test;
	const Material material = test.Load(R"({ "metallic": 1 })");
	CHECK(material.Metallic == 1.0f);
	CHECK(material.Roughness == 0.5f);
	CHECK(material.BaseColor == glm::vec4(1.0f));
}

TEST_CASE("Wrong values in a material file are ignored or moved into their limits")
{
	MaterialTestFile test;
	const Material material = test.Load(R"({
		"baseColor": [1, 0], "metallic": "yes", "roughness": 7, "ao": [0.5], "emissive": [0, "red", 0],
		"alphaMode": "Glass", "doubleSided": 1, "normalTexture": 5 })");
	CHECK(material.BaseColor == glm::vec4(1.0f));
	CHECK(material.Metallic == 0.0f);
	CHECK(material.Roughness == 1.0f);
	CHECK(material.AO == 1.0f);
	CHECK(material.EmissiveFactor == glm::vec3(0.0f));
	CHECK(material.Alpha == Material::AlphaMode::Opaque);
	CHECK_FALSE(material.DoubleSided);
	CHECK(material.NormalTexture == nullptr);
}

TEST_CASE("A broken material file is refused")
{
	MaterialTestFile test;
	Material material;
	CHECK_FALSE(LoadMaterial(test.File, material));  // There is no file yet
	fs::create_directories(test.Folder);
	for (const char* text : { "", "{ \"metallic\": ", "[1, 2]", "5" })
	{
		CAPTURE(text);
		std::ofstream(test.File) << text;
		CHECK_FALSE(LoadMaterial(test.File, material));
	}
}
```

**Update `Tests/src/AssetsTests.cpp`:**

```diff
 	CHECK(Assets::CleanID("./assets//birds/../Duck.glb") == "assets/Duck.glb");
 	CHECK(Assets::CleanID("assets/birds/../Duck.glb#mesh/0") == "assets/Duck.glb#mesh/0");
 	CHECK(Assets::CleanID("assets/Duck.glb#mesh/2/1") == "assets/Duck.glb#mesh/2/1");
+	CHECK(Assets::CleanID("assets/./Duck.glb#material/0") == "assets/Duck.glb#material/0");  // Chapter 56b
 }

 TEST_CASE("A # in a file name is not a part")
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/PathsTests.cpp
     src/SettingsTests.cpp
     src/AssetsTests.cpp
+    src/MaterialFileTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Paths.cpp
     src/VizEngine/Core/Settings.cpp
     src/VizEngine/Core/Assets.cpp
+    src/VizEngine/Core/MaterialFile.cpp
 src/VizEngine/Engine.cpp
     src/VizEngine/Core/Material.cpp
     # GUI
...
     src/VizEngine/Core/Paths.h
     src/VizEngine/Core/Settings.h
     src/VizEngine/Core/Assets.h
+    src/VizEngine/Core/MaterialFile.h
 src/VizEngine/Engine.h
     # Events headers
     src/VizEngine/Events/Event.h
```

---

## Step 6: Materials in Assets

**Update `VizEngine/src/VizEngine/Core/Assets.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Assets.h
 // Chapter 56: Asset Manager — loads every file once and gives the same object to everybody.
+// Chapter 56b: Shared Materials — materials, and textures as color or data.

 #pragma once

 #include "VizEngine/Core.h"
+#include "VizEngine/Core/Material.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Model.h"
 #include "VizEngine/OpenGL/Texture.h"
...
 namespace VizEngine
 {
 	/**
-	 * Owns the models, meshes and textures of the program. The ID of an asset is a text:
+	 * Owns the models, meshes, materials and textures of the program. The ID of an asset is a text:
 	 *   assets/Duck.glb             a file, see Paths (Chapter 55)
 	 *   assets/Duck.glb#mesh/0      a part of a glTF file, with its number in the file
 	 *   assets/Duck.glb#texture/0
+	 *   assets/Duck.glb#material/0
+	 *   assets/gold.material        a material file (Chapter 56b)
 	 *   builtin/cube                a shape of the engine: cube, pyramid,
 	 *   builtin/plane/20/5          plane with its size and the repeats of the texture,
 	 *   builtin/sphere/1/32         sphere with its radius and segments
...
 		 */
 		static std::shared_ptr<Mesh> GetMesh(const std::string& id);

+		/**
+		 * Never nullptr: a pink material shows where a file is missing (Chapter 56b).
+		 */
+		static std::shared_ptr<Material> GetMaterial(const std::string& id);
+
+		/**
+		 * Write a material to a file. The path becomes its ID (Chapter 56b).
+		 */
+		static bool SaveMaterial(const std::shared_ptr<Material>& material, const std::string& path);
+
 		/**
 		 * Never nullptr: a pink texture shows where a file is missing.
+		 * @param use If two materials use one image in different ways, it is loaded twice (Chapter 56b)
 		 */
-		static std::shared_ptr<Texture> GetTexture(const std::string& id);
+		static std::shared_ptr<Texture> GetTexture(const std::string& id, TextureUse use);

 		/**
 		 * The other way round. Empty for an object that does not come from here.
 		 */
 		static std::string FindID(const std::shared_ptr<Mesh>& mesh);
+		static std::string FindID(const std::shared_ptr<Material>& material);
 		static std::string FindID(const std::shared_ptr<Texture>& texture);

 		struct Entry
```

**Update `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```diff
 // VizEngine/src/VizEngine/Core/Assets.cpp

 #include "Assets.h"
+#include "VizEngine/Core/MaterialFile.h"
 #include "VizEngine/Core/Paths.h"
 #include "VizEngine/Log.h"

...
 {
 	static std::map<std::string, std::shared_ptr<Model>> s_Models;      // nullptr for a file that failed
 	static std::map<std::string, std::shared_ptr<Mesh>> s_Meshes;       // Only shapes. A model owns its meshes
-	static std::map<std::string, std::shared_ptr<Texture>> s_Textures;  // Files, and pink ones
+	static std::map<std::string, std::shared_ptr<Material>> s_Materials;  // Files, and pink ones
+	static std::map<std::pair<std::string, TextureUse>, std::shared_ptr<Texture>> s_Textures;  // The same
 	static std::set<std::string> s_MissingMeshes;                       // Already in the log

 	// =========================================================================
...
 	{
 		const size_t hash = id.rfind('#');
 		if (hash != std::string::npos &&
-			(id.compare(hash, 6, "#mesh/") == 0 || id.compare(hash, 9, "#texture/") == 0))
+			(id.compare(hash, 6, "#mesh/") == 0 || id.compare(hash, 10, "#material/") == 0 ||
+				id.compare(hash, 9, "#texture/") == 0))
 		{
 			return { id.substr(0, hash), id.substr(hash + 1) };
 		}
...
 		return nullptr;
 	}

-	std::shared_ptr<Texture> Assets::GetTexture(const std::string& id)
+	std::shared_ptr<Material> Assets::GetMaterial(const std::string& id)
 	{
 		const std::string clean = CleanID(id);
 		const std::string key = clean.empty() ? id : clean;
+		const auto known = s_Materials.find(key);
+		if (known != s_Materials.end())
+			return known->second;
+
+		auto material = std::make_shared<Material>();
+		const auto [file, part] = Split(key);
+		if (part.empty())
+		{
+			if (LoadMaterial(Paths::Resolve(file), *material))
+				return s_Materials[key] = material;
+		}
+		else if (const auto model = GetModel(file))
+		{
+			const auto& materials = model->GetMaterials();
+			for (size_t i = 0; i < materials.size(); i++)
+			{
+				if (part == "material/" + std::to_string(i))
+					return materials[i];
+			}
+		}
+
+		// As for textures: one pink material per ID
+		VP_CORE_ERROR("There is no material \"{}\", it will be pink", id);
+		material->Name = key;
+		material->BaseColor = glm::vec4(1.0f, 0.0f, 1.0f, 1.0f);
+		return s_Materials[key] = material;
+	}
+
+	bool Assets::SaveMaterial(const std::shared_ptr<Material>& material, const std::string& path)
+	{
+		const std::string clean = CleanID(path);
+		if (clean.empty() || !VizEngine::SaveMaterial(Paths::Resolve(clean), *material))
+			return false;
+
+		// From now on, this file is where the material comes from
+		std::erase_if(s_Materials, [&](const auto& entry) { return entry.second == material; });
+		s_Materials[clean] = material;
+		return true;
+	}
+
+	std::shared_ptr<Texture> Assets::GetTexture(const std::string& id, TextureUse use)
+	{
+		const std::string clean = CleanID(id);
+		const std::pair key{ clean.empty() ? id : clean, use };
 		const auto known = s_Textures.find(key);
 		if (known != s_Textures.end())
 			return known->second;

 		std::shared_ptr<Texture> texture;
-		const auto [file, part] = Split(key);
+		const auto [file, part] = Split(key.first);
 		if (part.empty())
 		{
-			texture = std::make_shared<Texture>(file);
+			texture = Texture::LoadFile(file, use);
 		}
 		else if (const auto model = GetModel(file))
 		{
-			const auto& textures = model->GetTextures();
+			const auto& textures = model->GetTextures(use);
 			for (size_t i = 0; i < textures.size(); i++)
 			{
 				if (textures[i] && part == "texture/" + std::to_string(i))
...
 		}

 		// One pink texture per ID, not one for all: FindID() must still know what is missing
-		if (!texture || texture->GetID() == 0)
+		if (!texture)
 		{
 			VP_CORE_ERROR("There is no texture \"{}\", it will be pink", id);
 			const unsigned char pink[] = { 255, 0, 255 };
-			texture = std::make_shared<Texture>(pink, 1, 1, 3);
-			texture->SetName(key);
+			texture = std::make_shared<Texture>(pink, 1, 1, 3, use);
+			texture->SetName(key.first);
 		}
 		return s_Textures[key] = texture;
 	}
...
 		return "";
 	}

+	std::string Assets::FindID(const std::shared_ptr<Material>& material)
+	{
+		if (!material) return "";
+		for (const auto& [id, loaded] : s_Materials)
+		{
+			if (loaded == material) return id;
+		}
+		for (const auto& [path, model] : s_Models)
+		{
+			for (size_t i = 0; model && i < model->GetMaterials().size(); i++)
+			{
+				if (model->GetMaterials()[i] == material) return path + "#material/" + std::to_string(i);
+			}
+		}
+		return "";
+	}
+
 	std::string Assets::FindID(const std::shared_ptr<Texture>& texture)
 	{
 		if (!texture) return "";
-		for (const auto& [id, loaded] : s_Textures)
+		for (const auto& [key, loaded] : s_Textures)
 		{
-			if (loaded == texture) return id;
+			if (loaded == texture) return key.first;
 		}
 		for (const auto& [path, model] : s_Models)
 		{
-			for (size_t i = 0; model && i < model->GetTextures().size(); i++)
+			if (!model) continue;
+			for (TextureUse use : { TextureUse::Color, TextureUse::Data })
 			{
-				if (model->GetTextures()[i] == texture) return path + "#texture/" + std::to_string(i);
+				const auto& textures = model->GetTextures(use);
+				for (size_t i = 0; i < textures.size(); i++)
+				{
+					if (textures[i] == texture) return path + "#texture/" + std::to_string(i);
+				}
 			}
 		}
 		return "";
...
 		}
 		for (const auto& [id, mesh] : s_Meshes)
 			list.push_back({ id, mesh.use_count() - 1 });
-		for (const auto& [id, texture] : s_Textures)
-			list.push_back({ id, texture.use_count() - 1 });
+		for (const auto& [id, material] : s_Materials)
+			list.push_back({ id, material.use_count() - 1 });
+		for (const auto& [key, texture] : s_Textures)
+			list.push_back({ key.first, texture.use_count() - 1 });
 		return list;
 	}

...
 	{
 		// Forget failures too, so a repaired file gets a second chance
 		s_MissingMeshes.clear();
+
+		// Materials first: they are users of textures and models
+		std::erase_if(s_Materials, [](const auto& entry) { return entry.second.use_count() == 1; });
 		std::erase_if(s_Models, [](const auto& entry) { return !entry.second || CountUsers(entry.second) == 0; });
 		std::erase_if(s_Meshes, [](const auto& entry) { return entry.second.use_count() == 1; });
 		std::erase_if(s_Textures, [](const auto& entry) { return entry.second.use_count() == 1; });
...
 		s_MissingMeshes.clear();
 		s_Models.clear();
 		s_Meshes.clear();
+		s_Materials.clear();
 		s_Textures.clear();
 	}
 }
```

**`GetMaterial()`** works like `GetTexture()`. It never returns `nullptr`. A missing file gives a pink material, one for each ID, so that `FindID()` still knows what is missing.

**The key of `s_Textures` has two parts**, the ID and the use. If one material uses an image as a color and another one as data, both are right, and the image is loaded twice.

**`SaveMaterial()` gives the material a new home.** Its old entry is removed and the path becomes its ID. After that, `GetMaterial()` with this path returns the object that you have just saved.

**In `RemoveUnused()`, the order matters now.** A material holds pointers to textures. As long as it exists, they have a user. So the materials go first, and then the textures have nobody left. Nothing else in `Assets` holds on to something in `Assets`, so one pass is enough.

---

## Step 7: The Sandbox

A material is now a small text file, and a new one takes a minute. We use that for something that has waited for a long time. Our ground is a marble table top, 20 meters wide. The pyramid wears the cloth of a chair, and the cube is a basket. They were good examples for textures, but together they do not look like a place. From this chapter on, the scene is a stone terrace by the sea.

This does not change what the chapter is about. The code would be the same for the old materials.

### Three Sets of Textures

The stone and the bricks come from [Poly Haven](https://polyhaven.com), a collection of textures and models. All of it is CC0: you can use it for anything, and you do not have to name anybody. We need three sets:

| Set | For |
|---|---|
| [large_grey_tiles](https://polyhaven.com/a/large_grey_tiles) | The ground |
| [medieval_red_brick](https://polyhaven.com/a/medieval_red_brick) | The cube |
| [white_sandstone_bricks_03](https://polyhaven.com/a/white_sandstone_bricks_03) | The pyramid |

Do this for each of them:

1. Open the page. Next to the download button, choose **1K** and **glTF**.
2. Download the set. You get a file such as `large_grey_tiles_1k.gltf.zip`.
3. Make a folder with the name of the set in `Sandbox/assets/polyhaven/`, and unpack the file into it. The images are then in `Sandbox/assets/polyhaven/large_grey_tiles/textures/`.

**These files are only decoration.** Without them, everything in this book works, and what is missing is pink. You can also take textures of your own: put their paths into the material files below.

They do not belong into your repository, because everybody can download them again:

**Update `.gitignore`:**

```diff
 # ImGui settings (regenerated)
 imgui.ini
+
+# Assets from polyhaven.com
+Sandbox/assets/polyhaven/
```

### The Files

Each material gets a file:

**Create `Sandbox/assets/materials/stone_floor.material`:**

```json
{
  "metallic": 0.0,
  "roughness": 0.5,
  "baseColorTexture": "assets/polyhaven/large_grey_tiles/textures/large_grey_tiles_diff_1k.jpg",
  "metallicRoughnessTexture": "assets/polyhaven/large_grey_tiles/textures/large_grey_tiles_rough_1k.jpg",
  "normalTexture": "assets/polyhaven/large_grey_tiles/textures/large_grey_tiles_nor_gl_1k.jpg",
  "baseColor": [0.95, 0.95, 0.95, 1.0]
}
```

**Create `Sandbox/assets/materials/sandstone.material`:**

```json
{
  "metallic": 0.0,
  "roughness": 1.0,
  "baseColorTexture": "assets/polyhaven/white_sandstone_bricks_03/textures/white_sandstone_bricks_03_diff_1k.jpg",
  "metallicRoughnessTexture": "assets/polyhaven/white_sandstone_bricks_03/textures/white_sandstone_bricks_03_rough_1k.jpg",
  "normalTexture": "assets/polyhaven/white_sandstone_bricks_03/textures/white_sandstone_bricks_03_nor_gl_1k.jpg"
}
```

**Create `Sandbox/assets/materials/brick.material`:**

```json
{
  "metallic": 0.0,
  "roughness": 1.0,
  "baseColorTexture": "assets/polyhaven/medieval_red_brick/textures/medieval_red_brick_diff_1k.jpg",
  "metallicRoughnessTexture": "assets/polyhaven/medieval_red_brick/textures/medieval_red_brick_arm_1k.jpg",
  "occlusionTexture": "assets/polyhaven/medieval_red_brick/textures/medieval_red_brick_arm_1k.jpg",
  "normalTexture": "assets/polyhaven/medieval_red_brick/textures/medieval_red_brick_nor_gl_1k.jpg",
  "baseColor": [1.0, 0.66, 0.55, 1.0]
}
```

**Create `Sandbox/assets/materials/sea.material`:**

```json
{
  "baseColor": [0.012, 0.035, 0.045, 1.0],
  "metallic": 0.0,
  "roughness": 0.24
}
```

**Create `Sandbox/assets/materials/gold.material`:**

```json
{
  "metallic": 1.0,
  "roughness": 1.0,
  "baseColorTexture": "assets/gltf-samples/Models/IridescentDishWithOlives/glTF/goldleaf_col.png",
  "metallicRoughnessTexture": "assets/gltf-samples/Models/IridescentDishWithOlives/glTF/goldleaf_orm.png",
  "normalTexture": "assets/gltf-samples/Models/IridescentDishWithOlives/glTF/goldleaf_nrm.png"
}
```

**Create `Sandbox/assets/materials/glass.material`:**

```json
{
  "baseColor": [0.35, 0.75, 0.8, 0.17],
  "roughness": 0.06
}
```

**Create `Sandbox/assets/materials/lamp.material`:**

```json
{
  "baseColor": [0.0, 0.0, 0.0, 1.0],
  "emissive": [1.5, 0.8, 0.28]
}
```

`metallic` and `roughness` are multiplied with the maps, so 1 means "take the map". Stone and brick are not metal, so there `metallic` is 0. The floor has a roughness of 0.5, which makes it smooth enough for weak reflections (**Chapter 49**).

The names of the files say what is in them. `arm` stands for ambient occlusion, roughness and metalness, one in each color channel. That is the order that glTF uses, so the file fits into both slots. `nor_gl` is a normal map for OpenGL, whose green channel points up (**Chapter 34**). Poly Haven also has `nor_dx`, where it points down.

Two sets have no map for the occlusion, and neither has gold: the red channel of its file contains the shadows of the olives from the original model. JSON has no comments, so the files cannot say that. This is a disadvantage of the format.

The sea has no texture at all. It is a dark and smooth surface, and nearly everything that you will see on it is the sky.

### The Code

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 public:
 	void OnCreate() override
 	{
-		// =========================================================================
-		// Load Texture Sets
-		// =========================================================================
-		// The maps of a set belong together: every bump is where its color is.
-		// The last file of a set holds roughness in G, metalness in B and, for some sets, occlusion in R
-		m_Marble = LoadTextureSet("AlphaBlendModeTest/glTF/MatBed_baseColor.jpg",
-			"AlphaBlendModeTest/glTF/MatBed_normal.jpg",
-			"AlphaBlendModeTest/glTF/MatBed_occlusionRoughnessMetallic.jpg");
-		m_Damask = LoadTextureSet("ChairDamaskPurplegold/glTF/chair_damask_basecolor.jpg",
-			"ChairDamaskPurplegold/glTF/chair_damask_normal.jpg",
-			"ChairDamaskPurplegold/glTF/chair_damask_roughmetal.jpg");
-		m_Damask.OcclusionTexture = nullptr;  // The red channel of this file is empty
-		m_Wicker = LoadTextureSet("ClearcoatWicker/glTF/wicker_basecolor.png",
-			"ClearcoatWicker/glTF/wicker_normal.png",
-			"ClearcoatWicker/glTF/wicker_occlusion-rough-metal.png");
-		m_Gold = LoadTextureSet("IridescentDishWithOlives/glTF/goldleaf_col.png",
-			"IridescentDishWithOlives/glTF/goldleaf_nrm.png",
-			"IridescentDishWithOlives/glTF/goldleaf_orm.png");
-		m_Gold.OcclusionTexture = nullptr;  // Holds the shadows of the olives in that model
-
 		// =========================================================================
 		// Build Scene
 		// =========================================================================
...
 		// Add a ground plane
 		const entt::entity groundEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/plane/20/5"), "Ground");
 		registry.get<VizEngine::Transform>(groundEntity).Position = glm::vec3(0.0f, -1.0f, 0.0f);
-		auto& ground = registry.get<VizEngine::MeshRenderer>(groundEntity);
-		ground.Surface = m_Marble;
-		ground.Surface.Roughness = 0.3f;  // Polished, so that it reflects the objects (Chapter 49)
+		registry.get<VizEngine::MeshRenderer>(groundEntity).Surface = GetMaterial("stone_floor");

 		m_SelectedObject = groundEntity;

...
 		registry.emplace<Spin>(pyramidEntity);
 		pyramid.Position = glm::vec3(-3.0f, -1.0f, 0.0f);
 		pyramid.Scale = glm::vec3(2.0f, 4.0f, 2.0f);
-		registry.get<VizEngine::MeshRenderer>(pyramidEntity).Surface = m_Damask;
+		registry.get<VizEngine::MeshRenderer>(pyramidEntity).Surface = GetMaterial("sandstone");

 		// Add a cube
 		const entt::entity cubeEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/cube"), "Cube");
...
 		registry.emplace<Spin>(cubeEntity);
 		cube.Position = glm::vec3(3.0f, 0.0f, 0.0f);
 		cube.Scale = glm::vec3(2.0f);
-		registry.get<VizEngine::MeshRenderer>(cubeEntity).Surface = m_Wicker;
+		registry.get<VizEngine::MeshRenderer>(cubeEntity).Surface = GetMaterial("brick");

 		// =========================================================================
 		// Load glTF Model
...
 				duckTransform.Position = glm::vec3(0.0f, -1.2f, 3.0f);  // Its lowest point is 0.2 above its origin
 				duckTransform.Scale = glm::vec3(0.02f);

-				// Copy material properties from glTF
+				// The material of the file, for all ducks together (Chapter 56b)
 				registry.get<VizEngine::MeshRenderer>(duckEntity).Surface = duckModel->GetMaterialForMesh(i);
 			}
 		}
...
 		auto& sphere = registry.get<VizEngine::Transform>(sphereEntity);
 		registry.emplace<Spin>(sphereEntity);
 		sphere.Position = glm::vec3(-1.5f, 0.0f, -4.0f);
-		registry.get<VizEngine::MeshRenderer>(sphereEntity).Surface = m_Gold;
+		registry.get<VizEngine::MeshRenderer>(sphereEntity).Surface = GetMaterial("gold");

 		// Add a transparent glass pane
 		const entt::entity glassEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/cube"), "Glass Pane");
 		auto& glassTransform = registry.get<VizEngine::Transform>(glassEntity);
 		glassTransform.Position = glm::vec3(0.0f, 3.0f, -2.0f);
 		glassTransform.Scale = glm::vec3(4.0f, 4.0f, 0.1f);
-
-		auto& glass = registry.get<VizEngine::MeshRenderer>(glassEntity);
-		glass.Surface.BaseColor = glm::vec4(0.3f, 0.6f, 0.9f, 0.4f);  // Blue tint, 40% opacity
+		registry.get<VizEngine::MeshRenderer>(glassEntity).Surface = GetMaterial("glass");

 		// =========================================================================
 		// Lighting
...
 			const entt::entity newEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/pyramid"), "Pyramid " + std::to_string(m_NextObjectID++));
 			registry.emplace<Spin>(newEntity);
 			registry.get<VizEngine::Transform>(newEntity).Scale = glm::vec3(2.0f, 4.0f, 2.0f);
-			registry.get<VizEngine::MeshRenderer>(newEntity).Surface = m_Damask;
+			registry.get<VizEngine::MeshRenderer>(newEntity).Surface = GetMaterial("sandstone");
 		}
 		uiManager.SameLine();
 		if (uiManager.Button("Add Cube"))
...
 			const entt::entity newEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/cube"), "Cube " + std::to_string(m_NextObjectID++));
 			registry.emplace<Spin>(newEntity);
 			registry.get<VizEngine::Transform>(newEntity).Scale = glm::vec3(2.0f);
-			registry.get<VizEngine::MeshRenderer>(newEntity).Surface = m_Wicker;
+			registry.get<VizEngine::MeshRenderer>(newEntity).Surface = GetMaterial("brick");
 		}
 		uiManager.SameLine();
 		if (uiManager.Button("Add Duck"))
...
 		{
 			const entt::entity newEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/sphere"), "Sphere " + std::to_string(m_NextObjectID++));
 			registry.emplace<Spin>(newEntity);
-			auto& surface = registry.get<VizEngine::MeshRenderer>(newEntity).Surface;
+			auto& surface = *registry.get<VizEngine::MeshRenderer>(newEntity).Surface;  // One of its own
 			surface.BaseColor = glm::vec4(0.8f, 0.2f, 0.2f, 1.0f);
 			surface.Metallic = 0.5f;
 			surface.Roughness = 0.3f;
...
 		return static_cast<float>(m_WindowWidth) / static_cast<float>(m_WindowHeight);
 	}

-	// Load a set of maps from the glTF sample models
-	static VizEngine::Material LoadTextureSet(const std::string& color, const std::string& normal, const std::string& orm)
+	// One of the material files of the project (Chapter 56b)
+	static std::shared_ptr<VizEngine::Material> GetMaterial(const std::string& name)
 	{
-		const std::string folder = "assets/gltf-samples/Models/";
-
-		VizEngine::Material material;
-		material.BaseColorTexture = VizEngine::Assets::GetTexture(folder + color);
-		material.NormalTexture = VizEngine::Assets::GetTexture(folder + normal);
-		material.MetallicRoughnessTexture = VizEngine::Assets::GetTexture(folder + orm);
-		material.OcclusionTexture = material.MetallicRoughnessTexture;
-
-		// The maps scale these factors, so 1 keeps the values of the maps
-		material.Roughness = 1.0f;
-		material.Metallic = 1.0f;
-		return material;
+		return VizEngine::Assets::GetMaterial("assets/materials/" + name + ".material");
 	}

 	// A small color grading LUT: dark colors turn toward teal, bright colors toward orange
...

 		// The light sits inside the sphere, where it cannot light the surface. Emission does that,
 		// but weaker than the light, or the sphere would look white
-		auto& surface = registry.get<VizEngine::MeshRenderer>(lamp).Surface;
-		surface.BaseColor = glm::vec4(0.0f, 0.0f, 0.0f, 1.0f);
-		surface.EmissiveFactor = color * 2.0f;
+		registry.get<VizEngine::MeshRenderer>(lamp).Surface = GetMaterial("lamp");

 		auto& light = registry.emplace<VizEngine::PointLight>(lamp);
 		light.Diffuse = color * 20.0f;
...
 		const entt::entity entity = m_Scene.Create("Instanced Cubes");
 		registry.emplace<VizEngine::Instances>(entity, instanceCount, matrices);
 		auto& object = registry.emplace<VizEngine::MeshRenderer>(entity, mesh);
-		object.Surface.BaseColor = glm::vec4(0.4f, 0.7f, 0.9f, 1.0f);  // Light blue
+		object.Surface->BaseColor = glm::vec4(0.4f, 0.7f, 0.9f, 1.0f);  // Light blue
 		m_Scene.SetEnabled(entity, false);

 		VP_INFO("Instancing demo ready: {} instances ({}x{} grid)", instanceCount, gridSize, gridSize);
...

 	// Assets
 	std::shared_ptr<VizEngine::Shader> m_DefaultLitShader;
-	VizEngine::Material m_Marble;
-	VizEngine::Material m_Damask;
-	VizEngine::Material m_Wicker;
-	VizEngine::Material m_Gold;

 	// Shadow map, normals, occlusion and other textures (Chapter 50)
 	bool m_ShowDebugViews = false;
```

The four members and `LoadTextureSet()` are gone. "Add Sphere" still sets its values in C++: a new object has a material of its own, so we may change it.

Now the panel:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine/Renderer/SSREffect.h>
 #include <VizEngine/Renderer/RenderPath.h>

+#include <cctype>
 #include <chrono>
 #include <cmath>
 #include <cstdint>
+#include <filesystem>
+#include <map>
 #include <memory>
 #include <string>
 #include <vector>
...
 	}

 	// The end of a long ID, with the name of the file, says more than its beginning
-	static std::string Shorten(const std::string& id)
+	static std::string Shorten(const std::string& id, size_t length = 40)
 	{
-		const size_t length = 40;
 		return id.size() <= length ? id : "..." + id.substr(id.size() - (length - 3));
 	}

...
 			uiManager.Separator();
 			const std::string mesh = VizEngine::Assets::FindID(object->MeshPtr);
 			uiManager.Text("Mesh: %s", mesh.empty() ? "(no ID)" : Shorten(mesh).c_str());
-			uiManager.Text("Material");
+			DrawMaterialOwner(uiManager, entity, object->Surface);
 			DrawPresets(uiManager, object->Surface);
-			uiManager.ColorEdit4("Color", &object->Surface.BaseColor.x);
-			uiManager.SliderFloat("Roughness", &object->Surface.Roughness, 0.05f, 1.0f);
-			uiManager.SliderFloat("Metallic", &object->Surface.Metallic, 0.0f, 1.0f);
-			uiManager.SliderFloat("AO", &object->Surface.AO, 0.0f, 1.0f);
-			uiManager.DragFloat3("Emissive", &object->Surface.EmissiveFactor.x, 0.05f, 0.0f, 100.0f);
+			uiManager.ColorEdit4("Color", &object->Surface->BaseColor.x);
+			uiManager.SliderFloat("Roughness", &object->Surface->Roughness, 0.05f, 1.0f);
+			uiManager.SliderFloat("Metallic", &object->Surface->Metallic, 0.0f, 1.0f);
+			uiManager.SliderFloat("AO", &object->Surface->AO, 0.0f, 1.0f);
+			uiManager.DragFloat3("Emissive", &object->Surface->EmissiveFactor.x, 0.05f, 0.0f, 100.0f);

 			// How the alpha is used, and the back of the surface (Chapter 42c)
 			using AlphaMode = VizEngine::Material::AlphaMode;
 			const char* const alphaModes[] = { "Opaque", "Mask", "Blend" };
-			int alphaMode = static_cast<int>(object->Surface.Alpha);
+			int alphaMode = static_cast<int>(object->Surface->Alpha);
 			if (uiManager.Combo("Alpha Mode", &alphaMode, alphaModes, 3))
-				object->Surface.Alpha = static_cast<AlphaMode>(alphaMode);
-			if (object->Surface.Alpha == AlphaMode::Mask)
-				uiManager.SliderFloat("Alpha Cutoff", &object->Surface.AlphaCutoff, 0.0f, 1.0f);
-			uiManager.Checkbox("Double-Sided", &object->Surface.DoubleSided);
+				object->Surface->Alpha = static_cast<AlphaMode>(alphaMode);
+			if (object->Surface->Alpha == AlphaMode::Mask)
+				uiManager.SliderFloat("Alpha Cutoff", &object->Surface->AlphaCutoff, 0.0f, 1.0f);
+			uiManager.Checkbox("Double-Sided", &object->Surface->DoubleSided);
 		}

 		if (auto* light = registry.try_get<VizEngine::PointLight>(entity))
...
 		uiManager.Text("Normal Mapping");
 		if (uiManager.Checkbox("Enable Normal Maps", &m_EnableNormalMaps))
 		{
-			// The renderer draws what the scene says, so change the scene
+			// The renderer draws what the materials say, so take their maps away and keep them here (Chapter 56b)
 			for (auto [entity, object] : registry.view<VizEngine::MeshRenderer>().each())
 			{
-				for (const auto* material : { &m_Marble, &m_Damask, &m_Wicker, &m_Gold })
-				{
-					if (object.Surface.BaseColorTexture == material->BaseColorTexture)
-						object.Surface.NormalTexture = m_EnableNormalMaps ? material->NormalTexture : nullptr;
-				}
+				if (!m_EnableNormalMaps && object.Surface->NormalTexture)
+					m_HiddenNormalMaps[object.Surface] = std::move(object.Surface->NormalTexture);
+			}
+			if (m_EnableNormalMaps)
+			{
+				for (auto& [material, map] : m_HiddenNormalMaps)
+					material->NormalTexture = map;
+				m_HiddenNormalMaps.clear();
 			}
 		}

...
 			bool show = m_Scene.IsEnabled(entity);
 			if (uiManager.Checkbox("Show Instancing Demo", &show))
 				m_Scene.SetEnabled(entity, show);
-			uiManager.ColorEdit3("Instance Color", &object.Surface.BaseColor.x);
+			uiManager.ColorEdit3("Instance Color", &object.Surface->BaseColor.x);
 			if (show)
 				uiManager.Text("%d cubes, drawn in 1 draw call", instances.Count);
 		}
...
 			m_SceneRenderer->SetCompareSSR(compareSSR);
 	}

-	// Copies a preset of the factory into the surface of an object (Chapter 42)
-	void DrawPresets(VizEngine::UIManager& uiManager, VizEngine::Material& surface)
+	// Where a material comes from, and who shares it (Chapter 56b)
+	void DrawMaterialOwner(VizEngine::UIManager& uiManager, entt::entity entity, std::shared_ptr<VizEngine::Material>& surface)
+	{
+		int users = 0;
+		for (auto [other, object] : m_Scene.GetRegistry().view<VizEngine::MeshRenderer>().each())
+			users += object.Surface == surface;
+
+		std::string id = VizEngine::Assets::FindID(surface);
+		uiManager.Text("Material: %s", id.empty() ? "(no ID)" : Shorten(id, 36).c_str());
+		uiManager.Text("Objects with this material: %d", users);
+
+		// A copy or a file would lose its normal map now
+		if (!m_EnableNormalMaps) return;
+
+		if (uiManager.Button("Make Unique"))
+			surface = std::make_shared<VizEngine::Material>(*surface);
+
+		// We do not write into glTF files
+		if (id.find('#') != std::string::npos) return;
+		uiManager.SameLine();
+		if (uiManager.Button("Save"))
+			VizEngine::Assets::SaveMaterial(surface, id.empty() ? FindFreeName(entity) : id);
+	}
+
+	// "assets/materials/Cube_1.material" for "Cube 1", with another number if the file exists (Chapter 56b)
+	std::string FindFreeName(entt::entity entity)
+	{
+		std::string name = m_Scene.GetRegistry().get<VizEngine::Name>(entity).Value;
+		for (char& c : name)
+		{
+			if (!std::isalnum(static_cast<unsigned char>(c))) c = '_';  // Not every character can be in a file name
+		}
+
+		std::string path = "assets/materials/" + name + ".material";
+		for (int i = 2; std::filesystem::exists(VizEngine::Paths::Resolve(path)); i++)
+			path = "assets/materials/" + name + "_" + std::to_string(i) + ".material";
+		return path;
+	}
+
+	// Gives an object a new material with the values of a preset (Chapter 42)
+	void DrawPresets(VizEngine::UIManager& uiManager, std::shared_ptr<VizEngine::Material>& surface)
 	{
 		const char* const presets[] = { "Choose...", "Gold", "Chrome", "Copper", "Plastic" };
 		int choice = 0;
...
 		if (choice == 4) preset = VizEngine::MaterialFactory::CreatePlastic();
 		if (!preset) return;

-		// A new material, because the old maps would change the values of the preset
-		surface = VizEngine::Material(glm::vec4(preset->GetAlbedo(), 1.0f), preset->GetMetallic(), preset->GetRoughness());
+		// A new material: the old one has maps, and other objects may use it (Chapter 56b)
+		surface = std::make_shared<VizEngine::Material>(glm::vec4(preset->GetAlbedo(), 1.0f), preset->GetMetallic(), preset->GetRoughness());
 	}

 	void OnEvent(VizEngine::Event& e) override
...

 	// Normal mapping
 	bool m_EnableNormalMaps = true;
+	std::map<std::shared_ptr<VizEngine::Material>, std::shared_ptr<VizEngine::Texture>> m_HiddenNormalMaps;

 	// Chapter 35: Instancing
 	std::shared_ptr<VizEngine::Shader> m_InstancedShader;
```

**"Make Unique" is one line**: a copy of the material, and a pointer to the copy. Nobody else has this pointer.

**"Save" is not there for a material of a glTF file.** We do not write into such files. Make it unique first, and save the copy.

**A preset is a new material now.** Before, it replaced the values in the copy of the object. If it did the same today, a gold preset on one cube would turn every brick cube into gold.

**"Enable Normal Maps" has to change the materials**, because objects have no values of their own any more. It takes the maps away and remembers them in `m_HiddenNormalMaps`. That is a list of materials, not of objects, so each shared material is in it once. While the maps are away, both buttons disappear. Otherwise "Save" would write a file without a normal map, and "Make Unique" a copy that never gets it back.

The switch works for every material in the scene now. Before, it knew only the four sets of the Sandbox and left the bottle alone.

### The Terrace

The materials are in place, but the objects are not. The duck stands behind everything, and a large pane of glass hangs in front of it. So we move a few things.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
 		auto& registry = m_Scene.GetRegistry();

-		// Add a ground plane
-		const entt::entity groundEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/plane/20/5"), "Ground");
+		// Add a ground plane: a terrace of 48 m, and its texture covers 3 m
+		const entt::entity groundEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/plane/48/16"), "Ground");
 		registry.get<VizEngine::Transform>(groundEntity).Position = glm::vec3(0.0f, -1.0f, 0.0f);
 		registry.get<VizEngine::MeshRenderer>(groundEntity).Surface = GetMaterial("stone_floor");

 		m_SelectedObject = groundEntity;

+		// Around it, the sea: one smooth plane that reaches to the horizon
+		const entt::entity seaEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/plane/900/1"), "Sea");
+		registry.get<VizEngine::Transform>(seaEntity).Position = glm::vec3(0.0f, -1.7f, 0.0f);
+		registry.get<VizEngine::MeshRenderer>(seaEntity).Surface = GetMaterial("sea");
+
 		// Add a pyramid
 		const entt::entity pyramidEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/pyramid"), "Pyramid");
 		auto& pyramid = registry.get<VizEngine::Transform>(pyramidEntity);
...
 				const entt::entity duckEntity = m_Scene.Add(duckModel->GetMeshes()[i], "Duck");
 				auto& duckTransform = registry.get<VizEngine::Transform>(duckEntity);
 				registry.emplace<Spin>(duckEntity);
-				duckTransform.Position = glm::vec3(0.0f, -1.2f, 3.0f);  // Its lowest point is 0.2 above its origin
-				duckTransform.Scale = glm::vec3(0.02f);
+				duckTransform.Position = glm::vec3(-4.3f, -1.16f, -1.8f);  // Its lowest point is 0.16 above its origin
+				duckTransform.Scale = glm::vec3(0.0165f);

 				// The material of the file, for all ducks together (Chapter 56b)
 				registry.get<VizEngine::MeshRenderer>(duckEntity).Surface = duckModel->GetMaterialForMesh(i);
...
 			const entt::entity bottleEntity = m_Scene.Add(bottleModel->GetMeshes()[0], "Water Bottle");
 			auto& bottle = registry.get<VizEngine::Transform>(bottleEntity);
 			registry.emplace<Spin>(bottleEntity);
-			bottle.Position = glm::vec3(1.5f, 0.042f, -5.0f);
+			bottle.Position = glm::vec3(0.6f, 0.042f, -5.4f);
 			bottle.Scale = glm::vec3(8.0f);
 			bottle.Rotation.y = glm::radians(-80.0f);  // Logo and display towards the camera
 			registry.get<VizEngine::MeshRenderer>(bottleEntity).Surface = bottleModel->GetMaterialForMesh(0);
...
 		// Add a transparent glass pane
 		const entt::entity glassEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/cube"), "Glass Pane");
 		auto& glassTransform = registry.get<VizEngine::Transform>(glassEntity);
-		glassTransform.Position = glm::vec3(0.0f, 3.0f, -2.0f);
-		glassTransform.Scale = glm::vec3(4.0f, 4.0f, 0.1f);
+		glassTransform.Position = glm::vec3(2.3f, 0.3f, -2.6f);  // In front of the cube
+		glassTransform.Rotation.y = glm::radians(-12.0f);
+		glassTransform.Scale = glm::vec3(2.6f, 2.6f, 0.06f);
 		registry.get<VizEngine::MeshRenderer>(glassEntity).Surface = GetMaterial("glass");

 		// =========================================================================
...
 		// Camera
 		// =========================================================================
 		m_CameraEntity = m_Scene.Create("Camera");
-		registry.emplace<VizEngine::CameraLens>(m_CameraEntity);
+		registry.emplace<VizEngine::CameraLens>(m_CameraEntity).FarPlane = 500.0f;  // The sea is wide
 		auto& cameraTransform = registry.emplace<VizEngine::Transform>(m_CameraEntity);
 		cameraTransform.Position = glm::vec3(0.0f, 6.0f, -15.0f);
 		cameraTransform.Rotation.x = 0.3f;  // Look slightly down, in radians
...
 	void CreateLamp()
 	{
 		auto& registry = m_Scene.GetRegistry();
-		const glm::vec3 color(1.0f, 0.3f, 0.05f);
+		const glm::vec3 color(1.0f, 0.65f, 0.34f);

 		const entt::entity lamp = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/sphere"), "Lamp");
 		auto& transform = registry.get<VizEngine::Transform>(lamp);
 		transform.Position = glm::vec3(0.0f, 0.0f, -1.7f);  // Relative to the pivot
-		transform.Scale = glm::vec3(0.2f);
+		transform.Scale = glm::vec3(0.15f);

 		// The light sits inside the sphere, where it cannot light the surface. Emission does that,
 		// but weaker than the light, or the sphere would look white
 		registry.get<VizEngine::MeshRenderer>(lamp).Surface = GetMaterial("lamp");

 		auto& light = registry.emplace<VizEngine::PointLight>(lamp);
-		light.Diffuse = color * 20.0f;
-		light.Range = 8.0f;
+		light.Diffuse = color * 8.0f;
+		light.Linear = 0.0f;
+		light.Quadratic = 0.5f;  // Bright near the lamp, and dark soon after
+		light.Range = 7.0f;

 		registry.emplace<Hover>(lamp).Height = 1.5f;

```

**The numbers of the planes** are the size in meters, and how often the texture repeats. The stones cover 48 meters and repeat 16 times, so one copy of the image is 3 meters wide, as on Poly Haven. The sea has no texture, so its second number does not matter. It is 900 meters wide, and lies 70 centimeters below the terrace.

**The far plane** has to reach the sea. With the 100 meters from before, it would end in the middle of the picture.

**The lamp** is weaker and less orange. It has `Linear` 0 and a large `Quadratic`, so it is bright from close by, and its light ends soon. That is how a small lamp looks at dusk. The old values lit half of the scene.

Build it, and look around. From now on, all pictures in this book show this place:

![The scene at dusk: a duck, a gold sphere, a water bottle, flowers in a vase and a brick cube behind a small pane of glass stand on a stone terrace. Behind it is the sea](../images/56b-terrace.png)

---

## Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure
build\bin\Debug\Sandbox.exe

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
./build/bin/Sandbox
```

### Check it

1. **Exact colors.** This is easier to see on cloth with thin threads than on stone. So here is the old scene once more, with the old textures in both pictures. Look at the pyramid, seen from the place where the program starts:

   | Chapter 56 | Chapter 56b |
   |---|---|
   | ![The pyramid with a pattern of gold threads. The outlines of the pattern are thin and dark](../images/56b-pow.png) | ![The same pyramid. The outlines of the pattern are brighter and wider](../images/56b-srgb.png) |

   Look at the curls. From this distance a thread is as thin as a pixel, so each pixel mixes gold and dark cloth. The mixed pixels are brighter now. Inside of the wide shapes, nothing has changed. In the whole picture, a third of all pixels differ by 1 of 255, which you cannot see. On the threads, it is more than 90.

2. **The bottle on the cube.** Add the line from the introduction again:

   ![The cube with the texture of the water bottle. The mountains point upwards, with the letters below them](../images/56b-upright.png)

   Remove it when you have seen it.

3. **Two ducks, one material.** Click "Add Duck" and set the position of the new duck to -6.6, -1.2 and -1.6. It is a little bigger than the old one. Select the old duck and change its color to green. Then start again, and click "Make Unique" before you change the color:

   | Shared | After "Make Unique" |
   |---|---|
   | ![A small and a big duck on the terrace, both green](../images/56b-shared.png) | ![The small duck is green, and the big one is yellow](../images/56b-unique.png) |

4. **The panel** tells you in advance how many objects a change will reach. Click "Add Cube" and select the old cube:

   ![The section Scene Objects for the cube: the ID of its mesh, the ID of its material, two objects with this material, and the buttons Make Unique and Save](../images/56b-panel.png)

5. **Save.** Click "Make Unique" for the cube. The line now says "(no ID)". Then click "Save". The material is now in `assets/materials/Cube.material` and has this path as its ID. Open the file and look at it. Then delete it, if you do not need it.

6. **A typing mistake.** Change `"metallic": 0.0` in `brick.material` to `"metallic": "yes"` and start the Sandbox. The log says:

   ```
   brick.material: "metallic" must be a number, not "yes"
   ```

   Remove a comma, and the file is not JSON any more. The cube is pink. Undo both.

7. **The list.** In the section "Assets", each material file has one line and each texture belongs to the materials that use it:

   ![The section Assets: three models, five shapes, seven material files and twelve textures with the number of their users](../images/56b-list.png)

---

## Limits of the Method

- **"Save" does not ask.** It overwrites the file of the material. There is no way back except version control.
- **A pink material can be saved too.** If a file is broken and you click "Save", the pink values replace what somebody could still have repaired.
- **All or nothing.** Two objects cannot share a material and differ only in their color. The second one needs a complete copy.
- **A model does not remember a change.** If you edit the material of the duck, it lasts until the program ends. Only a unique copy can be saved.
- **An image that is used as color and as data** is in the memory of the GPU twice.
- **The files are read once.** If you change one with an editor, you see it after the next start.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Textures are pale and much too bright | A color texture was created without `TextureUse::Color`, and the shader does not decode any more | Load it with `Assets::GetTexture(id, TextureUse::Color)` |
| Textures are too dark | Decoded twice: the `pow` is still in a shader | Remove it |
| Lighting on a normal map looks distorted | The normal map was loaded as a color | Use `TextureUse::Data` |
| A texture is upside down | It was loaded with `Texture(path)`, which flips | Use `Assets::GetTexture()` |
| Bumps look like dents on our own shapes | V is turned around before the tangents are calculated | Put the line at the end of the last loop |
| One object is edited, and others change too | They share the material | "Make Unique", or `std::make_shared<Material>(*surface)` in C++ |
| A pink object | The material file is missing or not valid JSON | Look for `There is no material` in the log |
| "Make Unique" and "Save" are missing | "Enable Normal Maps" is off | Switch it on |
| "Save" is missing | The material comes from a glTF file | "Make Unique" first |

---

## Milestone

**Chapter 56b Complete — Shared Materials**

At this point, your engine has:

**Shared materials.** One change reaches every object that uses the material, and an object can get a copy of its own.

**Material files**, short enough to write by hand, checked when they are read, and saved from the panel.

**Exact color textures.** The GPU decodes them before it filters. Data textures stay as they are.

**One orientation for all images.** Any material fits any mesh.

**Four more tests.**

---

## Exercises

1. **A way back.** Before **Save** overwrites a material, copy the old file to a second one with the ending `.bak`. Also hide **Save** for a pink material whose file is broken. *Check:* break a material file with a text editor and start the program. Nobody can destroy the file with a click.
2. **One material, many colors.** Give `MeshRenderer` a color that multiplies the one of its material. Now two objects can share a material and differ in their color. *Check:* start with one render path, and compare the picture with the other two. If they differ, you have missed a place that sends a material to a shader. If they agree, look at the instanced cubes too: all three paths draw them with the same function.

---

## What's Next

A material is a file now, and so are the shaders and the images. But after each change in one of them, we have to start the program again.

**Chapter 57: Hot Reload** watches the files. A changed shader, texture or material appears in the running program, and if the new version has an error, the old one stays.

> **Next:** [Chapter 57: Hot Reload](57_HotReload.md)

> **Previous:** [Chapter 56: Asset Manager](56_AssetManager.md)

> **Index:** [Table of Contents](INDEX.md)
