\newpage

# Chapter 34: Normal Mapping

Add per-pixel surface detail without increasing geometry, using tangent-space normal maps and a per-vertex TBN matrix.

---

## Introduction

Up to this point, the lighting in our engine computes shading based on **per-vertex normals** that are interpolated across each triangle. This produces smooth, accurate lighting for large-scale curvature, but every surface appears perfectly flat at close range. A brick wall, a cobblestone road, or a weathered metal panel all look like smooth planes under our current lighting model.

In the real world, surfaces have tiny bumps, grooves, and ridges that scatter light in complex patterns. Modelling this micro-geometry with actual triangles would be prohibitively expensive -- a single brick wall could require millions of polygons.

**Normal mapping** solves this by encoding surface detail into a texture. Instead of storing colour values, a normal map stores **perturbed normal vectors** at every texel. During shading, the fragment shader reads the per-pixel normal from the map and uses it for lighting instead of the smooth interpolated vertex normal. The geometry stays simple; only the lighting response changes.

### Why Normal Mapping Matters

| Without Normal Map | With Normal Map |
|--------------------|-----------------|
| Flat surface, uniform lighting | Rich surface detail, realistic light interaction |
| Lighting varies only with mesh curvature | Lighting responds to per-pixel bumps and grooves |
| Smooth, plastic appearance | Convincing stone, metal, fabric, skin |

The cost is minimal: one extra texture sample and a matrix multiply per fragment. The visual improvement is dramatic.

### What You Will Build

By the end of this chapter, you will have:

1. Extended the `Vertex` struct with tangent and bitangent vectors
2. Implemented a `ComputeTangents` utility using the edge/deltaUV method with Gram-Schmidt orthogonalization
3. Updated every mesh factory method and the glTF loader to produce tangent frames
4. Modified the vertex shader to build a TBN matrix and the fragment shader to sample a normal map

---

## Theory

### Tangent Space

Every point on a textured surface lives in a local coordinate system called **tangent space** (also called **texture space**). This coordinate system is defined by three orthogonal axes:

| Axis | Name | Direction |
|------|------|-----------|
| **T** | Tangent | Along the U texture coordinate (horizontal in the texture) |
| **B** | Bitangent | Along the V texture coordinate (vertical in the texture) |
| **N** | Normal | Perpendicular to the surface (what you already have) |

```
         N (Normal)
         ^
         |
         |
         +-------> T (Tangent, along U)
        /
       /
      v
     B (Bitangent, along V)
```

Together, T, B, and N form an orthonormal basis at each vertex. This basis lets you transform vectors between tangent space and world space.

### How Normal Maps Work

A normal map is an RGB texture where each texel encodes a direction:

```
Normal Map Texel:  (R, G, B)  in [0, 1]
                      |
                      v  (remap)
Tangent-Space Normal: (X, Y, Z) in [-1, 1]

Formula:  normal = texel * 2.0 - 1.0
```

Most texels in a normal map are a bluish-purple colour `(0.5, 0.5, 1.0)`, which maps to the tangent-space vector `(0, 0, 1)` -- pointing straight "up" from the surface. Deviations from this colour encode surface perturbations: bumps, ridges, and scratches.

> [!NOTE]
> Normal maps are authored in **tangent space**, which is why they appear predominantly blue. The blue channel (Z) is almost always close to 1.0, meaning the normal points mostly away from the surface with small X and Y perturbations.

### The TBN Matrix

To use a tangent-space normal in world-space lighting calculations, you need a transformation matrix. The **TBN matrix** is a 3x3 matrix whose columns are the tangent (T), bitangent (B), and normal (N) vectors, all transformed to world space:

```
TBN = [ T.x  B.x  N.x ]
      [ T.y  B.y  N.y ]
      [ T.z  B.z  N.z ]
```

Or equivalently in GLSL: `mat3 TBN = mat3(T, B, N);`

Multiplying a tangent-space normal by this matrix transforms it into world space:

```glsl
vec3 worldNormal = normalize(TBN * tangentSpaceNormal);
```

### Computing Tangents from Geometry

The tangent and bitangent vectors must align with the UV mapping of the mesh. Given a triangle with vertices `P0`, `P1`, `P2` and texture coordinates `(u0, v0)`, `(u1, v1)`, `(u2, v2)`, the two edges of the triangle can be expressed in terms of T and B:

```
Edge1 = P1 - P0 = deltaUV1.x * T + deltaUV1.y * B
Edge2 = P2 - P0 = deltaUV2.x * T + deltaUV2.y * B
```

Where:
```
deltaUV1 = (u1 - u0, v1 - v0)
deltaUV2 = (u2 - u0, v2 - v0)
```

This gives us a system of equations. Solving for T and B using the inverse of the UV delta matrix:

```
          1
T = ------------- * ( deltaUV2.y * Edge1 - deltaUV1.y * Edge2 )
     determinant

          1
B = ------------- * ( -deltaUV2.x * Edge1 + deltaUV1.x * Edge2 )
     determinant

Where:  determinant = deltaUV1.x * deltaUV2.y - deltaUV2.x * deltaUV1.y
```

In matrix form:

```
[ T ]       1       [ deltaUV2.y  -deltaUV1.y ] [ Edge1 ]
[   ] = --------- * [                         ] [       ]
[ B ]    det(UV)    [ -deltaUV2.x  deltaUV1.x ] [ Edge2 ]
```

### Per-Vertex Accumulation and Gram-Schmidt Orthogonalization

Because vertices are shared between multiple triangles, each triangle contributes its computed tangent to the shared vertices. After accumulating, you must:

1. **Normalize** the accumulated tangent
2. **Orthogonalize** it against the vertex normal using Gram-Schmidt:

```
T' = normalize( T - N * dot(N, T) )
```

This subtracts the component of T that lies along N, ensuring T is perpendicular to N.

3. **Compute the bitangent** from the cross product to guarantee a perfectly orthogonal frame:

```
B = cross(N, T') * handedness
```

The cross product gives one of two possible directions. The accumulated bitangent tells which one is right: `handedness` is `-1` if the two point in opposite directions, otherwise `+1`. It is negative when the UV mapping is **mirrored**. Modelers often do this to save texture space: the left and the right half of a character use the same part of the image, one of them mirrored.

> [!IMPORTANT]
> Gram-Schmidt orthogonalization is essential. Without it, non-uniform UV mapping or mesh deformation can produce a non-orthogonal TBN matrix, leading to skewed or incorrect lighting.

---

## Architecture Overview

Normal mapping requires changes across the entire vertex pipeline:

```
Vertex Struct          Mesh Layout             Vertex Shader
 + Tangent (vec3)       + Push<float>(3)       + aTangent (location 4)
 + Bitangent (vec3)     + Push<float>(3)       + aBitangent (location 5)
       |                       |                      |
       v                       v                      v
  Factory Methods        GPU Layout             TBN Matrix
  + ComputeTangents()    Stride: 19 floats      mat3(T, B, N)
       |                                              |
       v                                              v
  glTF Loader                                  Fragment Shader
  + Load TANGENT attr                          + Sample normal map
  + Fallback compute                           + Transform via TBN
```

The vertex stride increases from **13 floats** (vec4 + vec3 + vec4 + vec2) to **19 floats** (adding two vec3 fields). This is a fundamental change that affects every mesh in the engine -- all factory methods and the model loader must produce valid tangent data, even when no normal map is applied.

> [!NOTE]
> Even meshes that do not use normal maps must include tangent and bitangent data in their vertex buffer because the vertex layout is shared across all meshes. The shader simply ignores the TBN matrix when `u_UseNormalMap` is `false`.

---

## Step 1: Extend the Vertex Struct

Add `Tangent` and `Bitangent` fields to the `Vertex` struct, initialized to zero by default.

**Update `VizEngine/src/VizEngine/Core/Mesh.h`:**

```diff
         glm::vec4 Color;
         glm::vec2 TexCoords;
+        glm::vec3 Tangent = glm::vec3(0.0f);    // Tangent vector for normal mapping (Chapter 34)
+        glm::vec3 Bitangent = glm::vec3(0.0f);  // Bitangent vector for normal mapping (Chapter 34)

         Vertex() = default;
```

The constructors stay as they are: without an own value, tangent and bitangent start at zero. The actual values are computed later by `ComputeTangents()` or loaded from glTF data.

---

## Step 2: Update the Vertex Buffer Layout

The vertex buffer layout must match the new struct. Add two `Push<float>(3)` calls for the tangent and bitangent attributes.

**Update `VizEngine/src/VizEngine/Core/Mesh.cpp`:**

```diff
         layout.Push<float>(4);  // Color
         layout.Push<float>(2);  // TexCoords
+        layout.Push<float>(3);  // Tangent (Chapter 34)
+        layout.Push<float>(3);  // Bitangent (Chapter 34)

         m_VertexArray->LinkVertexBuffer(*m_VertexBuffer, layout);
```

Each `Push<float>(N)` call creates one vertex attribute at the next sequential location. The resulting layout is:

| Location | Attribute | Type | Components | Cumulative Offset (floats) |
|----------|-----------|------|------------|---------------------------|
| 0 | Position | vec4 | 4 | 0 |
| 1 | Normal | vec3 | 3 | 4 |
| 2 | Color | vec4 | 4 | 7 |
| 3 | TexCoords | vec2 | 2 | 11 |
| 4 | Tangent | vec3 | 3 | 13 |
| 5 | Bitangent | vec3 | 3 | 16 |

**Total stride: 19 floats = 76 bytes per vertex.**

---

## Step 3: Implement ComputeTangents

This is the core algorithm. It processes every triangle, computes tangent and bitangent vectors from the triangle edges and UV deltas, accumulates them per-vertex, then orthogonalizes.

**Update `VizEngine/src/VizEngine/Core/Mesh.cpp`:**

```diff
 #include "VizEngine/Log.h"

+#include <cmath>
+
 namespace VizEngine
 {
+    // =========================================================================
+    // Tangent Computation (Chapter 34: Normal Mapping)
+    // =========================================================================
+    static void ComputeTangents(std::vector<Vertex>& vertices,
+                                const std::vector<unsigned int>& indices)
+    {
+        // Zero out tangents/bitangents for accumulation
+        for (auto& v : vertices)
+        {
+            v.Tangent = glm::vec3(0.0f);
+            v.Bitangent = glm::vec3(0.0f);
+        }
+
+        // Process each triangle
+        for (size_t i = 0; i + 2 < indices.size(); i += 3)
+        {
+            Vertex& v0 = vertices[indices[i + 0]];
+            Vertex& v1 = vertices[indices[i + 1]];
+            Vertex& v2 = vertices[indices[i + 2]];
+
+            glm::vec3 edge1 = glm::vec3(v1.Position) - glm::vec3(v0.Position);
+            glm::vec3 edge2 = glm::vec3(v2.Position) - glm::vec3(v0.Position);
+
+            glm::vec2 deltaUV1 = v1.TexCoords - v0.TexCoords;
+            glm::vec2 deltaUV2 = v2.TexCoords - v0.TexCoords;
+
+            float det = deltaUV1.x * deltaUV2.y - deltaUV2.x * deltaUV1.y;
+            if (std::abs(det) < 1e-8f)
+                continue;  // Degenerate UV triangle, skip
+
+            float invDet = 1.0f / det;
+
+            glm::vec3 tangent;
+            tangent.x = invDet * (deltaUV2.y * edge1.x - deltaUV1.y * edge2.x);
+            tangent.y = invDet * (deltaUV2.y * edge1.y - deltaUV1.y * edge2.y);
+            tangent.z = invDet * (deltaUV2.y * edge1.z - deltaUV1.y * edge2.z);
+
+            glm::vec3 bitangent;
+            bitangent.x = invDet * (-deltaUV2.x * edge1.x + deltaUV1.x * edge2.x);
+            bitangent.y = invDet * (-deltaUV2.x * edge1.y + deltaUV1.x * edge2.y);
+            bitangent.z = invDet * (-deltaUV2.x * edge1.z + deltaUV1.x * edge2.z);
+
+            // Accumulate per-vertex (shared vertices get averaged)
+            v0.Tangent += tangent;
+            v1.Tangent += tangent;
+            v2.Tangent += tangent;
+
+            v0.Bitangent += bitangent;
+            v1.Bitangent += bitangent;
+            v2.Bitangent += bitangent;
+        }
+
+        // Normalize and orthogonalize (Gram-Schmidt)
+        for (auto& v : vertices)
+        {
+            const glm::vec3& n = v.Normal;
+            glm::vec3& t = v.Tangent;
+
+            if (glm::length(t) < 1e-6f)
+            {
+                // Fallback: generate tangent from normal
+                if (std::abs(n.x) < 0.9f)
+                    t = glm::normalize(glm::cross(n, glm::vec3(1.0f, 0.0f, 0.0f)));
+                else
+                    t = glm::normalize(glm::cross(n, glm::vec3(0.0f, 1.0f, 0.0f)));
+            }
+
+            // Gram-Schmidt: make tangent perpendicular to normal
+            t = glm::normalize(t - n * glm::dot(n, t));
+
+            // Compute bitangent from cross product (ensures orthogonal frame)
+            // The accumulated bitangent tells if the UV mapping is mirrored
+            glm::vec3 b = glm::cross(n, t);
+            float handedness = glm::dot(b, v.Bitangent) < 0.0f ? -1.0f : 1.0f;
+            v.Bitangent = b * handedness;
+        }
+    }
+
     Mesh::Mesh(const std::vector<Vertex>& vertices, const std::vector<unsigned int>& indices)
     {
```

### Algorithm Walkthrough

**Phase 1 -- Per-Triangle Tangent Computation:**

For each triangle, the algorithm:
1. Computes two edge vectors (`edge1`, `edge2`) from the triangle's positions
2. Computes the corresponding UV deltas (`deltaUV1`, `deltaUV2`)
3. Solves the 2x2 linear system for T and B using the inverse determinant
4. Skips degenerate triangles where the UV determinant is near zero (overlapping or collapsed UVs)
5. Accumulates the tangent and bitangent into all three vertices of the triangle

**Phase 2 -- Gram-Schmidt Orthogonalization:**

For each vertex, the algorithm:
1. Checks if the accumulated tangent is valid (non-zero length). If not, it generates a fallback tangent by crossing the normal with a reference axis
2. Subtracts the component of T along N (`t - n * dot(n, t)`) and normalizes
3. Recomputes the bitangent as `cross(N, T)` to guarantee an orthogonal frame, and flips it if the UV mapping is mirrored

> [!TIP]
> The fallback tangent generation handles edge cases like vertices with degenerate UVs (all triangles sharing the vertex were skipped). By crossing the normal with a reference axis, we always produce a valid tangent frame, even if it does not perfectly align with the texture.

---

## Step 4: Update Factory Methods

Every factory method must call `ComputeTangents` before constructing the mesh:

**Update `VizEngine/src/VizEngine/Core/Mesh.cpp`:**

```diff
         }

+        ComputeTangents(vertices, indices);
         return std::make_unique<Mesh>(vertices, indices);
     }
...
         };
         // Counter-clockwise when seen from above
         std::vector<unsigned int> indices = { 0, 3, 2, 2, 1, 0 };
+        ComputeTangents(vertices, indices);
         return std::make_unique<Mesh>(vertices, indices);
     }
...
         };

+        ComputeTangents(vertices, indices);
         return std::make_unique<Mesh>(vertices, indices);
     }
```

### CreateSphere

A curved surface is a good test for tangent frames, because they differ at every vertex. So we add a fourth shape, a **UV sphere**: rings of vertices from top to bottom, with `x` running around the sphere and `y` from pole to pole.

**Update `VizEngine/src/VizEngine/Core/Mesh.h`:**

```diff
         static std::unique_ptr<Mesh> CreateCube();
         static std::unique_ptr<Mesh> CreatePlane(float size = 1.0f, float uvRepeat = 1.0f);
+        static std::unique_ptr<Mesh> CreateSphere(float radius = 1.0f, int segments = 32);

     private:
```

**Update `VizEngine/src/VizEngine/Core/Mesh.cpp`:**

```diff
     }

+    std::unique_ptr<Mesh> Mesh::CreateSphere(float radius, int segments)
+    {
+        std::vector<Vertex> vertices;
+        std::vector<unsigned int> indices;
+
+        const glm::vec4 white(1.0f, 1.0f, 1.0f, 1.0f);
+        const float PI = 3.14159265359f;
+
+        // Generate vertices: rings from the top (y = 0) to the bottom (y = segments)
+        for (int y = 0; y <= segments; ++y)
+        {
+            for (int x = 0; x <= segments; ++x)
+            {
+                float xSegment = static_cast<float>(x) / static_cast<float>(segments);
+                float ySegment = static_cast<float>(y) / static_cast<float>(segments);
+
+                // Spherical coordinates
+                float xPos = std::cos(xSegment * 2.0f * PI) * std::sin(ySegment * PI);
+                float yPos = std::cos(ySegment * PI);
+                float zPos = std::sin(xSegment * 2.0f * PI) * std::sin(ySegment * PI);
+
+                // On a unit sphere, the position is also the normal
+                glm::vec3 normal(xPos, yPos, zPos);
+
+                // Seen from outside, x runs from right to left and y from top to bottom.
+                // U runs from left to right and V from bottom to top, so both are reversed
+                glm::vec2 texCoords(1.0f - xSegment, 1.0f - ySegment);
+
+                vertices.emplace_back(
+                    glm::vec4(normal * radius, 1.0f),
+                    normal,
+                    white,
+                    texCoords
+                );
+            }
+        }
+
+        // Generate indices: two triangles per quad
+        for (int y = 0; y < segments; ++y)
+        {
+            for (int x = 0; x < segments; ++x)
+            {
+                unsigned int current = static_cast<unsigned int>(y * (segments + 1) + x);
+                unsigned int next = current + static_cast<unsigned int>(segments + 1);
+
+                indices.push_back(current);
+                indices.push_back(current + 1);
+                indices.push_back(next);
+
+                indices.push_back(current + 1);
+                indices.push_back(next + 1);
+                indices.push_back(next);
+            }
+        }
+
+        ComputeTangents(vertices, indices);
+        return std::make_unique<Mesh>(vertices, indices);
+    }
+
 }  // namespace VizEngine
```

Every ring has `segments + 1` vertices. The first and the last vertex are at the same position, but have the U coordinates 1 and 0. Without the double vertex, the texture would run backwards through the last column.

The pattern is the same for every factory method: define geometry as before, call `ComputeTangents`, then construct the `Mesh`. Tangent computation runs once at mesh creation time, not every frame.

---

## Step 5: Update the glTF Loader

The glTF format supports an optional `TANGENT` attribute. When present, it is stored as a **vec4** where `xyz` is the tangent direction and `w` is the handedness sign (+1 or -1) used to reconstruct the bitangent. When absent, we compute tangents ourselves, almost as in the factory methods.

### Loading the TANGENT Attribute

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
                 //--------------------------------------------------------------
+                // TANGENT — optional (Chapter 34)
+                // vec4: xyz = tangent direction, w = handedness sign
+                //--------------------------------------------------------------
+                const float* tangents = nullptr;
+                if (primitive.attributes.find("TANGENT") != primitive.attributes.end())
+                {
+                    int tanIdx = primitive.attributes.at("TANGENT");
+                    if (tanIdx >= 0 && tanIdx < static_cast<int>(gltfModel.accessors.size()))
+                    {
+                        const auto& tanAccessor = gltfModel.accessors[tanIdx];
+                        if (ValidateAttributeBuffer(gltfModel, tanAccessor, vertexCount, 4, "TANGENT"))
+                            tangents = GetBufferData<float>(gltfModel, tanAccessor);
+                    }
+                }
+
+                //--------------------------------------------------------------
                 // Build vertex array
                 //--------------------------------------------------------------
```

### Applying Tangent Data Per-Vertex

When tangent data is available from glTF, the bitangent is reconstructed from the cross product of the normal and tangent, scaled by the handedness sign:

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
                         : glm::vec4(1.0f);

+                    if (tangents)
+                    {
+                        v.Tangent = glm::vec3(
+                            tangents[i * 4 + 0],
+                            tangents[i * 4 + 1],
+                            tangents[i * 4 + 2]
+                        );
+                        float handedness = tangents[i * 4 + 3];  // +1 or -1
+                        v.Bitangent = glm::cross(v.Normal, v.Tangent) * handedness;
+                    }
+
                     vertices.push_back(v);
                 }
```

> [!NOTE]
> The glTF specification stores tangents as vec4 rather than storing a separate bitangent. The `w` component encodes **handedness** -- whether the bitangent points along `cross(N, T)` (+1) or against it (-1). This is more compact (4 floats instead of 6) and avoids ambiguity in mirrored UV islands.

### Fallback: Compute Tangents When Not Provided

Many glTF files do not include pre-computed tangent data. In that case, we use the edge/deltaUV method of the factory methods, but without the handedness test:

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
 #include "tiny_gltf.h"
 #include "stb_image.h"

+#include <cmath>
 #include <cstdint>
 #include <filesystem>
...
                 }

+                // Chapter 34: Compute tangents if not provided by glTF
+                if (!tangents && !vertices.empty() && !indices.empty())
+                {
+                    // Same edge/deltaUV method as in the Mesh factory methods, but without the handedness test
+                    for (auto& v : vertices)
+                    {
+                        v.Tangent = glm::vec3(0.0f);
+                        v.Bitangent = glm::vec3(0.0f);
+                    }
+
+                    for (size_t ti = 0; ti + 2 < indices.size(); ti += 3)
+                    {
+                        Vertex& v0 = vertices[indices[ti + 0]];
+                        Vertex& v1 = vertices[indices[ti + 1]];
+                        Vertex& v2 = vertices[indices[ti + 2]];
+
+                        glm::vec3 edge1 = glm::vec3(v1.Position) - glm::vec3(v0.Position);
+                        glm::vec3 edge2 = glm::vec3(v2.Position) - glm::vec3(v0.Position);
+                        glm::vec2 dUV1 = v1.TexCoords - v0.TexCoords;
+                        glm::vec2 dUV2 = v2.TexCoords - v0.TexCoords;
+
+                        float det = dUV1.x * dUV2.y - dUV2.x * dUV1.y;
+                        if (std::abs(det) < 1e-8f) continue;
+                        float invDet = 1.0f / det;
+
+                        glm::vec3 tan;
+                        tan.x = invDet * (dUV2.y * edge1.x - dUV1.y * edge2.x);
+                        tan.y = invDet * (dUV2.y * edge1.y - dUV1.y * edge2.y);
+                        tan.z = invDet * (dUV2.y * edge1.z - dUV1.y * edge2.z);
+
+                        v0.Tangent += tan; v1.Tangent += tan; v2.Tangent += tan;
+                    }
+
+                    for (auto& v : vertices)
+                    {
+                        const glm::vec3& n = v.Normal;
+                        glm::vec3& t = v.Tangent;
+                        if (glm::length(t) < 1e-6f)
+                        {
+                            t = (std::abs(n.x) < 0.9f)
+                                ? glm::normalize(glm::cross(n, glm::vec3(1, 0, 0)))
+                                : glm::normalize(glm::cross(n, glm::vec3(0, 1, 0)));
+                        }
+                        t = glm::normalize(t - n * glm::dot(n, t));
+                        v.Bitangent = glm::cross(n, t);
+                    }
+                }
+
                 m_Model->m_Meshes.push_back(std::make_shared<Mesh>(vertices, indices));
```

> [!TIP]
> **Do not call `ComputeTangents()` here.** The texture constructor for files flips the image, so on our own meshes V points up. The images inside a glTF file are not flipped, so on a model V points down. `ComputeTangents()` compares the bitangent with the direction of V. On a model it would see every normal UV mapping as mirrored, turn the bitangent around, and all bumps would look like dents.
>
> The green channel of a normal map means "up in the image", and `cross(N, T)` points up in the image if the mapping is not mirrored. So the loader takes `cross(N, T)` as it is. A model with mirrored UVs and a normal map should bring its own `TANGENT` data.

---

## Step 6: Update the Vertex Shader

The vertex shader declares two new input attributes (`aTangent`, `aBitangent`) and constructs the TBN matrix by transforming all three basis vectors to world space.

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 layout (location = 2) in vec4 aColor;
 layout (location = 3) in vec2 aTexCoord;
+layout (location = 4) in vec3 aTangent;    // Chapter 34: Normal Mapping
+layout (location = 5) in vec3 aBitangent;  // Chapter 34: Normal Mapping

 out vec3 v_FragPos;
...
 out vec2 v_TexCoord;
 out vec4 v_FragPosLightSpace;  // Position in light space for shadow mapping
+out mat3 v_TBN;                // Tangent-Bitangent-Normal matrix

 uniform mat4 u_Model;
...
     // Transform position to light space for shadow mapping
     v_FragPosLightSpace = u_LightSpaceMatrix * worldPos;
+
+    // Build TBN matrix for normal mapping
+    // T and B lie in the surface, so they transform like positions, not like normals
+    vec3 T = normalize(mat3(u_Model) * aTangent);
+    vec3 B = normalize(mat3(u_Model) * aBitangent);
+    vec3 N = normalize(v_Normal);
+    v_TBN = mat3(T, B, N);

     gl_Position = u_MVP * aPos;
```

> [!NOTE]
> The normal matrix (`transpose(inverse(mat3(model)))`) is only for normals. It keeps the normal perpendicular to the surface when an object is scaled differently per axis. Tangent and bitangent run **along** the surface, so the model matrix itself is correct for them.

---

## Step 7: Update the Fragment Shader

The fragment shader declares the normal map sampler and a boolean toggle. When enabled, it samples the normal map, remaps from `[0,1]` to `[-1,1]`, and transforms the result to world space using the interpolated TBN matrix.

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 in vec2 v_TexCoord;
 in vec4 v_FragPosLightSpace;
+in mat3 v_TBN;

 // Light
...
 // Shadow mapping
 uniform sampler2D u_ShadowMap;
+
+// Normal mapping
+uniform sampler2D u_NormalTexture;
+uniform bool u_UseNormalMap;

 // Calculate shadow with PCF (0.0 = lit, 1.0 = in shadow, in between = soft edge)
...
     vec3 norm = normalize(v_Normal);

+    // Replace it with the normal from the normal map
+    if (u_UseNormalMap)
+    {
+        vec3 normalMap = texture(u_NormalTexture, v_TexCoord).rgb;
+        normalMap = normalMap * 2.0 - 1.0;    // [0,1] -> [-1,1] tangent space
+        norm = normalize(v_TBN * normalMap);  // Transform to world space via TBN
+    }
+
     // Direction from the fragment towards the light (opposite of the light's direction)
     vec3 lightDir = normalize(-u_LightDirection);
```

The rest of `main()` stays the same. Diffuse, specular and shadow bias all use `norm`, so they pick up the new normal automatically.

### The Normal Map Pipeline in Detail

```
1. Sample texture:   normalMap = texture(u_NormalTexture, uv).rgb
                     Result: (0.5, 0.5, 1.0) for a flat surface

2. Remap to [-1,1]:  normalMap = normalMap * 2.0 - 1.0
                     Result: (0.0, 0.0, 1.0) -- pointing along tangent-space Z

3. Transform:        norm = normalize(v_TBN * normalMap)
                     Result: world-space normal, perturbed by the map

4. Use in lighting:  All subsequent dot(norm, lightDir), dot(norm, halfDir) use
                     the perturbed normal for per-pixel detail
```

When `u_UseNormalMap` is `false`, the shader falls back to the interpolated vertex normal, and the TBN matrix is simply unused.

---

## Step 8: Material Integration

The shader now has `u_NormalTexture` and `u_UseNormalMap` uniforms. Four small changes connect them to the scene.

### Extend Material Struct (Material.h)

Add `NormalTexture` to the `Material` struct from Chapter 20:

**Update `VizEngine/src/VizEngine/Core/Material.h`:**

```diff
         std::shared_ptr<Texture> BaseColorTexture = nullptr;  // nullptr = use solid color
+        std::shared_ptr<Texture> NormalTexture = nullptr;     // Chapter 34: Normal Mapping

         Material() = default;
```

### glTF Normal Texture Loading (Model.cpp)

Add one line to `LoadMaterials()` to extract the normal texture index:

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
             if (pbr.baseColorTexture.index >= 0)
                 material.BaseColorTexture = LoadTexture(gltfModel, pbr.baseColorTexture.index);
+
+            // Normal texture
+            if (gltfMat.normalTexture.index >= 0)
+                material.NormalTexture = LoadTexture(gltfModel, gltfMat.normalTexture.index);

             m_Model->m_Materials.push_back(std::move(material));
```

### Extend SceneObject (SceneObject.h)

An object needs a place for its normal map, next to `TexturePtr`:

**Update `VizEngine/src/VizEngine/Core/SceneObject.h`:**

```diff
         float Roughness = 0.5f;                      // 0 = smooth, 1 = rough (used by the lighting in Chapter 17)
         std::shared_ptr<Texture> TexturePtr;        // Optional texture
+        std::shared_ptr<Texture> NormalTexturePtr;  // Optional normal map (Chapter 34)

         // State
```

### Wiring Normal Texture in the Sandbox

`RenderSingleObject()` binds the normal map and sets the shader flags. Add the members for the switch and the sphere at the same time:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		m_DefaultLitShader->SetInt("u_MainTex", 0);

+		// Normal map (texture unit 2)
+		bool useNormalMap = m_EnableNormalMaps && obj.NormalTexturePtr;
+		if (useNormalMap)
+		{
+			obj.NormalTexturePtr->Bind(2);
+			m_DefaultLitShader->SetInt("u_NormalTexture", 2);
+		}
+		m_DefaultLitShader->SetBool("u_UseNormalMap", useNormalMap);
+
 		renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), *m_DefaultLitShader);
 	}
...
 	float m_OutlineScale = 1.05f;

+	// Normal mapping
+	bool m_EnableNormalMaps = true;
+	std::shared_ptr<VizEngine::Mesh> m_SphereMesh;
+
 	// Duck model assets (for spawning)
 	std::shared_ptr<VizEngine::Mesh> m_DuckMesh;
```

Texture slot 0 is used by the albedo map (`u_MainTex`), and slot 1 by the shadow map (`u_ShadowMap`). So the normal map (`u_NormalTexture`) gets slot 2. The boolean `u_UseNormalMap` lets the shader fall back to vertex normals when no normal map is available.

Models bring their own normal map, if they have one. Copy it like the base color texture:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 					duckObj.TexturePtr = material.BaseColorTexture;
 				}
+				duckObj.NormalTexturePtr = material.NormalTexture;
 			}
 		}
```

> [!TIP]
> You can control the "strength" of normal mapping by blending between the flat tangent-space normal `(0,0,1)` and the sampled value before transforming:
> ```glsl
> vec3 normalMap = texture(u_NormalTexture, v_TexCoord).rgb * 2.0 - 1.0;
> normalMap = mix(vec3(0.0, 0.0, 1.0), normalMap, u_NormalStrength);
> norm = normalize(v_TBN * normalMap);
> ```
> This is not implemented in the current shader but is a common extension.

---

## Step 9: Give the Scene Its Normal Maps

The duck has no normal map, but our other textures do. An artist makes the maps of a surface together, as a **texture set**. All maps of a set share the same UVs, so every bump is exactly where the color shows it. A normal map from a different set would put bumps where the eye sees none.

Download the normal maps of the marble, the damask and the wicker. We also take a fourth set, gold leaf, for a new sphere:

```bash
# Windows (PowerShell)
curl.exe -L --create-dirs -o "VizEngine/assets/gltf-samples/Models/#1" "https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/{AlphaBlendModeTest/glTF/MatBed_normal.jpg,ChairDamaskPurplegold/glTF/chair_damask_normal.jpg,ClearcoatWicker/glTF/wicker_normal.png,IridescentDishWithOlives/glTF/goldleaf_col.png,IridescentDishWithOlives/glTF/goldleaf_nrm.png}"

# Linux
curl -L --create-dirs -o "VizEngine/assets/gltf-samples/Models/#1" "https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/{AlphaBlendModeTest/glTF/MatBed_normal.jpg,ChairDamaskPurplegold/glTF/chair_damask_normal.jpg,ClearcoatWicker/glTF/wicker_normal.png,IridescentDishWithOlives/glTF/goldleaf_col.png,IridescentDishWithOlives/glTF/goldleaf_nrm.png}"
```

The build copies the folders of the first three sets already. Add the fourth:

**Update `Sandbox/CMakeLists.txt`:**

```diff
         "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/ChairDamaskPurplegold/glTF"
         "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/ChairDamaskPurplegold/glTF"
+    COMMAND ${CMAKE_COMMAND} -E copy_directory
+        "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/IridescentDishWithOlives/glTF"
+        "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/IridescentDishWithOlives/glTF"
```

| Color texture | Normal map |
|---|---|
| ![Wicker weave with brown strands](../images/34-wicker-color.png) | ![The same weave in light blue: the upper edge of each strand is turquoise, the lower edge is purple](../images/34-wicker-normal.png) |

These are two maps of the wicker set. In the normal map, flat areas have the color `(0.5, 0.5, 1.0)`. More red means that the normal leans to the right, and more green means that it leans up. So the upper edge of a strand is turquoise, and the lower edge is purple.

Create the sphere mesh and load the maps in `OnCreate()`. Then give each object the normal map of its set:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		m_CubeMesh = std::shared_ptr<VizEngine::Mesh>(VizEngine::Mesh::CreateCube().release());
 		m_PlaneMesh = std::shared_ptr<VizEngine::Mesh>(VizEngine::Mesh::CreatePlane(20.0f, 5.0f).release());
+		m_SphereMesh = std::shared_ptr<VizEngine::Mesh>(VizEngine::Mesh::CreateSphere(1.0f, 32).release());

 		// =========================================================================
...
 		m_Wicker.BaseColorTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/ClearcoatWicker/glTF/wicker_basecolor.png");
+		m_Gold.BaseColorTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/IridescentDishWithOlives/glTF/goldleaf_col.png");
+
+		m_Marble.NormalTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/AlphaBlendModeTest/glTF/MatBed_normal.jpg");
+		m_Damask.NormalTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/ChairDamaskPurplegold/glTF/chair_damask_normal.jpg");
+		m_Wicker.NormalTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/ClearcoatWicker/glTF/wicker_normal.png");
+		m_Gold.NormalTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/IridescentDishWithOlives/glTF/goldleaf_nrm.png");

 		// =========================================================================
...
 		ground.TexturePtr = m_Marble.BaseColorTexture;
+		ground.NormalTexturePtr = m_Marble.NormalTexture;

 		// Add a pyramid
...
 		pyramid.TexturePtr = m_Damask.BaseColorTexture;
+		pyramid.NormalTexturePtr = m_Damask.NormalTexture;

 		// Add a cube
...
 		cube.TexturePtr = m_Wicker.BaseColorTexture;
+		cube.NormalTexturePtr = m_Wicker.NormalTexture;

 		// =========================================================================
...
 			VP_ERROR("Failed to load Duck model!");
 		}
+
+		// Add a sphere
+		auto& sphere = m_Scene.Add(m_SphereMesh, "Sphere");
+		sphere.ObjectTransform.Position = glm::vec3(-1.5f, 0.0f, -4.0f);
+		sphere.TexturePtr = m_Gold.BaseColorTexture;
+		sphere.NormalTexturePtr = m_Gold.NormalTexture;

 		// Add a transparent glass pane
...
 	VizEngine::Material m_Wicker;
+	VizEngine::Material m_Gold;
 	std::shared_ptr<VizEngine::Mesh> m_PyramidMesh;
```

The buttons that add objects use the same textures, so they need the normal maps too:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			newObj.ObjectTransform.Scale = glm::vec3(2.0f, 4.0f, 2.0f);
 			newObj.TexturePtr = m_Damask.BaseColorTexture;
+			newObj.NormalTexturePtr = m_Damask.NormalTexture;
...
 			newObj.ObjectTransform.Scale = glm::vec3(2.0f);
 			newObj.TexturePtr = m_Wicker.BaseColorTexture;
+			newObj.NormalTexturePtr = m_Wicker.NormalTexture;
```

A checkbox in the **OpenGL Essentials** panel lets us compare:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		}

+		if (uiManager.CollapsingHeader("Normal Mapping (Ch 34)"))
+		{
+			uiManager.Checkbox("Enable Normal Maps", &m_EnableNormalMaps);
+		}
+
 		uiManager.EndWindow();
 	}
```

---

## Step 10: Build and Run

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

1. The strands of the wicker cube look round, and each one is bright on the side that faces the light. The damask of the pyramid shows its threads, the marble has fine cracks, and the gold sphere has creases. The outline of the cube stays straight, because the geometry did not change.
2. Turn off **Enable Normal Maps** in **OpenGL Essentials**. The colors stay, but every surface looks like a printed photo.
3. Change the light direction in the **Lighting** panel. The bright sides of the strands move with the light.
4. Shadows, glass pane, outline and skybox work as before.

| Normal maps off | Normal maps on |
|---|---|
| ![Wicker cube with flat sides, like a printed photo](../images/34-normal-maps-off.png) | ![The same cube with round strands, each with its own highlight and shadow side](../images/34-normal-maps-on.png) |

Both pictures use the same meshes and the same light. Only the **Enable Normal Maps** checkbox is different. **Enable Outlines** is off in both, so that the outline of the ground does not cross the picture.

| Normal maps off | Normal maps on |
|---|---|
| ![Gold sphere from close by: it is smooth, and its highlight is a round white spot](../images/34-sphere-off.png) | ![The same sphere with fine creases: the edge of the highlight is torn, and thin lines catch the light](../images/34-sphere-on.png) |

This is the gold sphere, seen from above and very close. On a sphere, the tangent frame is different at every vertex. The creases catch the light on the same side everywhere, and no triangle edges are visible, so the frames are correct.

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| **Lighting looks unchanged with normal map** | `u_UseNormalMap` not set to `true` | Check that the object has a `NormalTexturePtr` and that `RenderSingleObject()` sets the uniform |
| **Bumps look like dents, or light comes from the wrong side** | Normal map stored in DirectX convention (Y-flipped) | Negate the green channel: `normalMap.y = -normalMap.y` before transforming |
| **Black or dark patches on mesh** | TBN matrix has zero-length vectors | Check that `ComputeTangents` is called; verify UVs are not degenerate |
| **Seams visible at UV island boundaries** | Tangent discontinuity at UV seams | This is expected; average tangents at shared vertices or use MikkTSpace for production |
| **Normal map has no effect on glTF model** | Model lacks UV coordinates | Normal maps require valid texture coordinates; check `TEXCOORD_0` attribute |
| **Shadows disappear when normal maps are on** | Normal map bound to the slot of the shadow map | Slot 1 belongs to the shadow map, use slot 2 |
| **Crash in ComputeTangents** | An index is larger than the number of vertices | Check the index generation of the mesh. Empty arrays are fine |
| **glTF model tangents look wrong** | Handedness sign ignored | Multiply bitangent by `tangents[i * 4 + 3]` (the w component) |

---

## Best Practices

### 1. Normal Map Authoring

Normal maps should be:
- **Tangent-space** (not object-space or world-space) for maximum portability
- **Stored in linear colour space** (no sRGB gamma correction on load)
- **OpenGL convention** by default (Y-up). If using DirectX-convention maps, negate the green channel

> [!IMPORTANT]
> When loading normal map textures, make sure the texture loader does **not** apply sRGB-to-linear conversion. Normal maps store direction data, not colour data. Loading them as sRGB will distort the encoded normals and produce incorrect lighting.

### 2. Tangent Computation Alternatives

The edge/deltaUV method used in this chapter is straightforward and correct for most cases. For production engines, consider:

| Method | Pros | Cons |
|--------|------|------|
| **Edge/DeltaUV (this chapter)** | Simple, no dependencies | Can produce seam artifacts on complex UV layouts |
| **MikkTSpace** | Industry standard, matches most DCC tools | Requires external library, more complex integration |
| **Pre-computed in DCC tool** | Best quality, artist-controlled | Requires export pipeline support |

### 3. Performance Considerations

- **Vertex size increase**: 13 to 19 floats per vertex (46% more vertex data). For vertex-bound scenes, this matters
- **Fragment cost**: One texture sample + one matrix-vector multiply per fragment when normal mapping is active
- **Memory**: One additional texture per material that uses normal mapping

For most scenes, the fragment cost is negligible compared to the visual improvement.

### 4. When to Use Normal Maps

| Use Case | Recommendation |
|----------|---------------|
| Brick, stone, concrete | Excellent -- high-frequency detail without geometry |
| Metal panels, rivets | Excellent -- sharp detail responds well |
| Organic surfaces (skin, bark) | Good -- subtle detail improves realism |
| Large-scale curvature | Poor -- use actual geometry instead |
| Distant objects | Unnecessary -- detail not visible; save texture memory |

---

## Milestone

**Chapter 34 Complete -- Normal Mapping**

You have:

- Extended the `Vertex` struct with `Tangent` and `Bitangent` vectors (vec3 each)
- Updated the vertex buffer layout from 13 to 19 floats per vertex
- Implemented `ComputeTangents()` with edge/deltaUV computation and Gram-Schmidt orthogonalization
- Added `CreateSphere()`, and made all four factory methods compute tangent frames
- Updated the glTF loader to read the `TANGENT` attribute (vec4 with handedness) or fall back to automatic computation
- Built the TBN matrix in the vertex shader from transformed tangent, bitangent, and normal vectors
- Sampled and applied normal maps in the fragment shader using the `[0,1]` to `[-1,1]` remap and TBN transformation
- Extended `Material` struct with `NormalTexture`, loaded from glTF `normalTexture.index`
- Added `NormalTexturePtr` to `SceneObject`, and wired `u_NormalTexture` and `u_UseNormalMap` in `RenderSingleObject()`

Your engine now supports **per-pixel surface detail** through normal mapping. Flat geometry can exhibit the appearance of complex surface structure -- bricks, scratches, fabric weave, pores -- all without adding a single triangle. This technique is foundational to modern real-time rendering and works in the same way with the PBR lighting that follows in later chapters.

---

## What's Next

In **Chapter 35: Instancing**, we will render many copies of the same mesh in a single draw call using hardware instancing, dramatically reducing draw call overhead for scenes with repeated geometry.

> **Previous:** [Chapter 33: Blending and Transparency](33_BlendingTransparency.md) | **Next:** [Chapter 35: Instancing](35_Instancing.md)
