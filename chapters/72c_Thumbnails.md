\newpage

# Chapter 72c: Thumbnails

The pictures of the asset browser survive the end of the program. Textures, skies and scenes get pictures too, and a file under the mouse is shown large. Most of the work moves into threads.

---

## Introduction

Search for `diff` in the asset browser. In our example assets, this finds the color textures:

![The asset browser before this chapter: all textures have the same green icon](../images/72c-before.png)

Textures are pictures already, and we still show none of them. The other problem comes at the next start. **Chapter 72b** loaded all your models to photograph them, and has forgotten everything.

So let us write the pictures into a folder. That takes ten lines. The difficult question comes after it: tomorrow, is the picture still true? The author of a material can have changed its texture in the meantime. The file of the material is the same as yesterday, and the picture is wrong.

**This chapter's solution** finds out which files are behind an asset, by reading their text. Their times and sizes become a part of the name under which we keep the picture. If one of the files changes, we look for another name, and find nothing. The old picture is never shown again.

The idea to keep from this chapter:

> **A kept picture is only worth something if we know what it was made from.**

---

## What We're Building

![The same search with pictures: cobblestones, bricks, concrete, tiles and metal](../images/72c-textures.png)

| Class / File | Description |
|---|---|
| **Image** | Pixels in memory: read a file, make it smaller, write a PNG. Without OpenGL, so any thread can use it. |
| **AssetFiles** | Which files an asset is made from, and what they are like now. |
| **PictureFolder.h** | Names, reading and writing of the kept pictures, and a limit for their folder. |
| **Previews** update | Looks into the folder first, and gives the work to threads. Takes the picture of a saved scene. |
| **AssetList** update | Finds the texture that belongs to a part of a model. |
| **SceneFiles**, **ViewportPanel** update | Say when a scene was saved, and where the camera is. |
| **AssetPanel** update | Pictures of any shape, a large one at the mouse, more options. |

---

## Background

### Where a picture comes from

There are three ways now, and the order is important:

```mermaid
flowchart TD
    A[Somebody sees an asset] --> B[Thread: which files are behind it?]
    B --> C{Picture in the folder?}
    C -->|yes| D[Thread: read it]
    C -->|no| E{Texture or sky?}
    E -->|yes| F[Thread: read the file, make it smaller]
    E -->|no| G[Main thread: studio, in a quiet moment]
    F --> H[Show it, then a thread writes it]
    G --> H
    D --> I[Show it]
```

Only the studio needs OpenGL, so only the studio has to wait until you do nothing. The other two ways also work while you move the mouse, and while a game plays.

### Names instead of dates

The usual way is to write down the date of the original. Godot has a small text file next to each picture for it. The standard for Linux desktops writes it into the picture. The program reads the date, compares, and decides.

We need more than one date. A picture of a prefab depends on its models, their materials, their textures, on the angle and on the color of the background. We put all of this into one text, the *stamp* of **Chapter 72b**, and calculate a number from it, a *hash*. The number is the name of the picture. An example:

```text
/home/you/Game/assets/materials/brick.material
1
assets/materials/brick.material 1785012345 412
assets/polyhaven/.../medieval_red_brick_diff_1k.jpg 1784011111 853211
35.000000 20.000000 0.070000 0.070000 0.070000      ->  62473991ca3481b5.png
```

The first line is the asset, the second one the version of our method. Now nobody has to compare anything. Is there a file with this name? Then it is the right one. The Unreal Engine keeps its converted textures and shaders in the same way, and calls it the *derived data cache*.

The price is that old pictures stay in the folder. Nobody asks for them, but nobody deletes them either. For this, the folder gets a limit in the last step.

### Time and size, or the contents?

A hash of the contents of all files would be safer. But then we would have to read all of them again, and that is the work that we want to avoid. Time and size cost a few microseconds for each file. The mistake that is left is harmless: after a `git checkout`, files have a new time, and we make some pictures again for nothing.

---

## Step 1: Images Without OpenGL

A thread must not call OpenGL. Our `Texture` loads the file and gives it to the GPU in one step, so we need something that only knows the pixels:

**Create `VizEngine/src/VizEngine/Core/Image.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Image.h
// Chapter 72c: Thumbnails — pixels in memory: read from a file, made smaller, written as PNG. Without OpenGL.

#pragma once

#include "VizEngine/Core.h"

#include "glm.hpp"

#include <filesystem>
#include <vector>

namespace VizEngine
{
	/** Different threads can work on different images, because nothing here needs the GPU. */
	struct VizEngine_API Image
	{
		int Width = 0;
		int Height = 0;
		std::vector<unsigned char> Pixels;  // Red, green, blue and alpha. The highest row comes first, as in a file

		bool IsEmpty() const { return Pixels.empty(); }

		/**
		 * An HDR file gets a brightness that shows its colors.
		 * @param maxSize The longer side is not longer than this. 0: as it is
		 * @return An empty image if the file cannot be read
		 */
		static Image Read(const std::filesystem::path& file, int maxSize = 0);

		/** Width and height, only from the beginning of the file. 0 if it cannot be read. */
		static glm::ivec2 ReadSize(const std::filesystem::path& file);

		bool Write(const std::filesystem::path& file) const;  // As PNG

		void Shrink(int maxSize);
		void Flip();  // OpenGL has the lowest row first
	};
}
```

The library `stb_image` is compiled into the engine, and on Windows a program cannot see what is inside of a DLL. So this class belongs to the engine, although only the editor uses it.

**Create `VizEngine/src/VizEngine/Core/Image.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Image.cpp

#include "Image.h"
#include "VizEngine/Core/Paths.h"

#include "stb_image.h"
#include "stb_image_write.h"  // Comes with tinygltf

#include <algorithm>
#include <cmath>
#include <memory>

namespace VizEngine
{
	// Each new pixel is the average of all old ones that it covers. A single one of them would flicker
	template <typename T>
	static std::vector<float> Average(const T* pixels, glm::ivec2 from, glm::ivec2 to)
	{
		std::vector<float> result;
		result.reserve(4 * static_cast<size_t>(to.x) * to.y);
		for (int y = 0; y < to.y; y++)
		{
			const int top = static_cast<int>(static_cast<int64_t>(y) * from.y / to.y);
			const int bottom = static_cast<int>(static_cast<int64_t>(y + 1) * from.y / to.y);
			for (int x = 0; x < to.x; x++)
			{
				const int left = static_cast<int>(static_cast<int64_t>(x) * from.x / to.x);
				const int right = static_cast<int>(static_cast<int64_t>(x + 1) * from.x / to.x);
				glm::vec4 sum(0.0f);
				for (int row = top; row < bottom; row++)
				{
					const T* pixel = pixels + 4 * (static_cast<size_t>(row) * from.x + left);
					for (int column = left; column < right; column++, pixel += 4)
						sum += glm::vec4(pixel[0], pixel[1], pixel[2], pixel[3]);
				}
				sum /= static_cast<float>((bottom - top) * (right - left));
				result.insert(result.end(), { sum.x, sum.y, sum.z, sum.w });
			}
		}
		return result;
	}

```

To make an image smaller, we could take every fourth pixel. From a picture of thin lines, only some of the lines would be left. The average of all pixels under a new one keeps their brightness.

**Continue `VizEngine/src/VizEngine/Core/Image.cpp`:**

```cpp
	static glm::ivec2 FitSize(glm::ivec2 size, int maxSize)
	{
		const int longest = std::max(size.x, size.y);
		if (maxSize <= 0 || longest <= maxSize) return size;
		return glm::max(glm::ivec2(1), glm::ivec2(glm::round(glm::vec2(size) * (static_cast<float>(maxSize) / longest))));
	}

	// The brightness of a sky can be anything, so half of the pixels become darker than a middle gray
	static void ShowHDR(std::vector<float>& pixels)
	{
		std::vector<float> lights;
		for (size_t i = 0; i < pixels.size(); i += 4)
			lights.push_back(glm::dot(glm::vec3(pixels[i], pixels[i + 1], pixels[i + 2]), glm::vec3(0.2126f, 0.7152f, 0.0722f)));
		const auto middle = lights.begin() + static_cast<std::ptrdiff_t>(lights.size() / 2);
		std::nth_element(lights.begin(), middle, lights.end());
		const float exposure = 0.3f / std::max(*middle, 0.0001f);
		for (size_t i = 0; i < pixels.size(); i++)
		{
			const float light = exposure * std::max(pixels[i], 0.0f);
			pixels[i] = i % 4 == 3 ? 255.0f : 255.0f * std::pow(light / (1.0f + light), 1.0f / 2.2f);  // Reinhard (Chapter 39)
		}
	}

	static std::vector<unsigned char> ToBytes(const std::vector<float>& pixels)
	{
		std::vector<unsigned char> bytes(pixels.size());
		std::transform(pixels.begin(), pixels.end(), bytes.begin(), [](float value) { return static_cast<unsigned char>(value + 0.5f); });
		return bytes;
	}

```

A sky in an HDR file has no fixed brightness. A night can have 0.001, and a sunny day 50. With one exposure for all of them, one would be black and the other one white. So we look for the brightness in the middle: half of the pixels are darker. It becomes 0.3, and the curve of **Chapter 39** does the rest. The average would not work, because the sun alone can be a thousand times brighter than everything else together.

**Continue `VizEngine/src/VizEngine/Core/Image.cpp`:**

```cpp
	Image Image::Read(const std::filesystem::path& file, int maxSize)
	{
		const std::string name = Paths::ToUtf8(file);
		glm::ivec2 whole(0);
		int channels = 0;
		if (stbi_is_hdr(name.c_str()))
		{
			const std::unique_ptr<float, void (*)(void*)> pixels(stbi_loadf(name.c_str(), &whole.x, &whole.y, &channels, 4), stbi_image_free);
			if (!pixels) return {};
			const glm::ivec2 size = FitSize(whole, maxSize);
			std::vector<float> smaller = Average(pixels.get(), whole, size);
			ShowHDR(smaller);
			return { size.x, size.y, ToBytes(smaller) };
		}
		const std::unique_ptr<unsigned char, void (*)(void*)> pixels(stbi_load(name.c_str(), &whole.x, &whole.y, &channels, 4), stbi_image_free);
		if (!pixels) return {};
		const glm::ivec2 size = FitSize(whole, maxSize);
		if (size != whole)
			return { size.x, size.y, ToBytes(Average(pixels.get(), whole, size)) };
		return { size.x, size.y, { pixels.get(), pixels.get() + 4 * static_cast<size_t>(size.x) * size.y } };
	}

	glm::ivec2 Image::ReadSize(const std::filesystem::path& file)
	{
		glm::ivec2 size(0);
		int channels = 0;
		return stbi_info(Paths::ToUtf8(file).c_str(), &size.x, &size.y, &channels) ? size : glm::ivec2(0);
	}

	bool Image::Write(const std::filesystem::path& file) const
	{
		return !IsEmpty() && stbi_write_png(Paths::ToUtf8(file).c_str(), Width, Height, 4, Pixels.data(), 4 * Width) != 0;
	}

	void Image::Shrink(int maxSize)
	{
		const glm::ivec2 size = FitSize({ Width, Height }, maxSize);
		if (IsEmpty() || size == glm::ivec2(Width, Height)) return;
		Pixels = ToBytes(Average(Pixels.data(), { Width, Height }, size));
		Width = size.x;
		Height = size.y;
	}

	void Image::Flip()
	{
		const std::ptrdiff_t row = 4 * static_cast<std::ptrdiff_t>(Width);
		for (int y = 0; y < Height / 2; y++)
			std::swap_ranges(Pixels.begin() + y * row, Pixels.begin() + (y + 1) * row, Pixels.end() - (y + 1) * row);
	}
}
```

An HDR image is made smaller first, and gets its curve after that. The other way round, a small bright lamp would lose its light before it is part of the average.

Now the library that writes PNG files. It is a single header, and lies in the folder of `tinygltf` since **Chapter 18**. Somebody only has to compile it:

**Update `VizEngine/vendor/stb_image/stb_image.cpp`:**

```diff
 #define STB_IMAGE_IMPLEMENTATION
 #define STBI_WINDOWS_UTF8  // Chapter 55: file names are UTF-8, as in the rest of the engine
 #include "stb_image.h"
+
+// Chapter 72c: it comes with tinygltf, which does not need it
+#define STB_IMAGE_WRITE_IMPLEMENTATION
+#define STBIW_WINDOWS_UTF8
+#include "stb_image_write.h"
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Input.cpp
     src/VizEngine/Core/InputActions.cpp
     src/VizEngine/Core/Paths.cpp
+    src/VizEngine/Core/Image.cpp
     src/VizEngine/Core/Settings.cpp
     src/VizEngine/Core/Assets.cpp
     src/VizEngine/Core/MaterialFile.cpp
...
     src/VizEngine/Core/Input.h
     src/VizEngine/Core/InputActions.h
     src/VizEngine/Core/Paths.h
+    src/VizEngine/Core/Image.h
     src/VizEngine/Core/Settings.h
     src/VizEngine/Core/Assets.h
     src/VizEngine/Core/MaterialFile.h
...
     target_compile_options(VizEngine PRIVATE
         -Wall -Wextra -Wpedantic
     )
+    # Not our code, and stb_image_write.h has many warnings (Chapter 72c)
+    set_source_files_properties(vendor/stb_image/stb_image.cpp PROPERTIES COMPILE_OPTIONS -w)
 endif()

 # =============================================================================
```

The last lines switch off the warnings for this one file. They come from the libraries, and we would have to read past them in each build.

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/CPUTimer.h"
 #include "VizEngine/Core/GameClock.h"
 #include "VizEngine/Core/Paths.h"
+#include "VizEngine/Core/Image.h"
 #include "VizEngine/Core/Settings.h"

 // Subsystems accessible to applications
```

### A switch for everybody

`Texture` tells `stb_image` to turn an image upside down, reads it, and switches it off again. This was fine as long as nobody else read an image. With a thread, the main thread can load a sky in the same moment in which the thread reads a texture, and that one is upside down too.

The library has a second function, which changes the setting only for the thread that calls it:

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
         const std::string file = Paths::ToUtf8(Paths::Resolve(path));  // Chapter 55

         // Flip texture vertically (OpenGL expects bottom-left origin)
-        stbi_set_flip_vertically_on_load(1);
+        stbi_set_flip_vertically_on_load_thread(1);
         
         // Load image (force 4 channels - RGBA)
         unsigned char* pixels = stbi_load(file.c_str(), &m_Width, &m_Height, &m_BPP, 4);

-        // The flip flag is global in stb_image: reset it, or later glTF images would be flipped too
-        stbi_set_flip_vertically_on_load(0);
+        // Reset it, or later glTF images would be flipped too. Only for this thread: others read images now (Chapter 72c)
+        stbi_set_flip_vertically_on_load_thread(0);

         if (!pixels)
         {
...
         const std::string file = Paths::ToUtf8(Paths::Resolve(filepath));  // Chapter 55

         // stb_image loads the top row first, OpenGL expects the bottom row first
-        stbi_set_flip_vertically_on_load(1);
+        stbi_set_flip_vertically_on_load_thread(1);
         float* data = stbi_loadf(file.c_str(), &width, &height, &channels, 3);  // Floating-point data, always RGB
-        stbi_set_flip_vertically_on_load(0);
+        stbi_set_flip_vertically_on_load_thread(0);

         if (!data)
         {
```

Our threads never call it, so for them the setting is always off.

### Tests

**Create `Tests/src/ThumbnailTests.cpp`:**

```cpp
// Tests/src/ThumbnailTests.cpp
// Chapter 72c: Thumbnails — images without OpenGL.

#include <doctest.h>

#include <VizEngine/Core/Image.h>
#include <VizEngine/Core/Paths.h>

#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

namespace fs = std::filesystem;
using namespace VizEngine;

struct ThumbnailFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheThumbnailTests";
	ThumbnailFixture()
	{
		fs::remove_all(Folder);
		fs::create_directories(Folder / "assets/my models");
		fs::create_directories(Folder / "resources/shaders");
		Write("Game.vizproject", R"({ "name": "VizPsyche Tests", "assets": "assets" })");
		Write("paths.json", R"({ "engine": "resources", "project": "Game.vizproject" })");
		REQUIRE(Paths::Init(Folder / "paths.json").empty());
	}
	~ThumbnailFixture() { fs::remove_all(Folder); }

	void Write(const std::string& path, const std::string& text) const
	{
		std::ofstream(Folder / fs::path(std::u8string(path.begin(), path.end())), std::ios::binary) << text;
	}
};

static Image MakeImage(int width, int height)
{
	Image image{ width, height, {} };
	for (int i = 0; i < width * height; i++)
		image.Pixels.insert(image.Pixels.end(), { static_cast<unsigned char>(10 * i), 0, 200, 255 });
	return image;
}

TEST_CASE_FIXTURE(ThumbnailFixture, "An image comes back from its file, also with a name that is not English")
{
	const std::u8string name = u8"Größe.png";
	const Image image = MakeImage(3, 2);
	REQUIRE(image.Write(Folder / name));
	CHECK(Image::ReadSize(Folder / name) == glm::ivec2(3, 2));
	const Image read = Image::Read(Folder / name);
	CHECK(read.Width == 3);
	CHECK(read.Height == 2);
	CHECK(read.Pixels == image.Pixels);

	CHECK(Image::Read(Folder / "none.png").IsEmpty());
	CHECK(Image::ReadSize(Folder / "none.png") == glm::ivec2(0));
	CHECK_FALSE(Image().Write(Folder / "empty.png"));
}

TEST_CASE("A smaller image has the average of the old pixels, and the same shape")
{
	Image image = MakeImage(4, 2);  // 0 10 20 30, then 40 50 60 70
	image.Shrink(2);
	CHECK(image.Width == 2);
	CHECK(image.Height == 1);
	CHECK(image.Pixels == std::vector<unsigned char>{ 25, 0, 200, 255, 45, 0, 200, 255 });

	Image narrow = MakeImage(1, 25);
	narrow.Shrink(5);
	CHECK(narrow.Width == 1);  // Never 0
	CHECK(narrow.Height == 5);

	Image small = MakeImage(4, 2);
	small.Shrink(100);
	CHECK(small.Width == 4);
}

TEST_CASE("Flipping changes the order of the rows, and nothing in them")
{
	Image image = MakeImage(1, 3);
	image.Flip();
	CHECK(image.Pixels[0] == 20);
	CHECK(image.Pixels[4] == 10);
	CHECK(image.Pixels[8] == 0);
}

TEST_CASE_FIXTURE(ThumbnailFixture, "A dark sky and a bright one are both visible")
{
	// Four numbers for each pixel: red, green, blue and an exponent for all three. 128 is 1, and each step doubles the light
	const auto write = [&](const char* name, char exponent)
	{
		std::string text = "#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 1 +X 4\n";
		for (const int light : { 64, 128, 128, 192 })
			text += std::string(3, static_cast<char>(light)) + exponent;
		Write(name, text);
	};
	write("night.hdr", 118);
	write("day.hdr", static_cast<char>(138));
	const Image night = Image::Read(Folder / "night.hdr"), day = Image::Read(Folder / "day.hdr");
	REQUIRE(night.Width == 4);
	CHECK(night.Pixels == day.Pixels);
	CHECK(night.Pixels[4] > 100);
	CHECK(night.Pixels[4] < 160);
	CHECK(night.Pixels[0] < night.Pixels[4]);
	CHECK(night.Pixels[12] > night.Pixels[4]);
	CHECK(night.Pixels[3] == 255);
}
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/GameScreenTests.cpp
     src/AssetBrowserTests.cpp
     src/PreviewTests.cpp
+    src/ThumbnailTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

---

## Step 2: What Is It Made From?

We want to know all files behind an asset. The engine could tell us after it has loaded the asset, but loading is what we want to avoid. The answer is also in the text of the files:

- A material, a prefab and a scene contain paths. All of them begin with `assets/` or `resources/`.
- A `.gltf` file names its images and its data after the word `uri`, relative to its own folder.

**Create `Editor/src/Core/AssetFiles.h`:**

```cpp
// Editor/src/Core/AssetFiles.h
// Chapter 72c: Thumbnails — which files an asset is made from, without loading it.

#pragma once

#include <cstdint>
#include <filesystem>
#include <map>
#include <string>
#include <vector>

namespace Editor
{
	/** A material is not only its own file. It looks different too when one of its textures changes. */
	struct FilesBehind
	{
		std::vector<std::string> Files;  // The asset itself comes first
		std::string Stamp;               // Time and size of each of them. Another text means that something has changed
		std::filesystem::file_time_type Newest = std::filesystem::file_time_type::min();
	};

	/** Reads the text of the files, and remembers it. Only for one thread at a time. */
	class AssetFiles
	{
	public:
		/** Everything that this asset uses, and what those files use. For a part of a model, the files of the whole model. */
		FilesBehind Look(const std::string& id);

	private:
		struct File
		{
			std::filesystem::file_time_type Time = std::filesystem::file_time_type::min();
			std::uintmax_t Size = 0;
			std::vector<std::string> Uses;
		};
		const File& Read(const std::string& path);

		std::map<std::string, File> m_Known;
	};
}
```

**Create `Editor/src/Core/AssetFiles.cpp`:**

```cpp
// Editor/src/Core/AssetFiles.cpp

#include "AssetFiles.h"
#include "AssetList.h"

#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <cstdlib>
#include <fstream>
#include <iterator>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	// A glTF file writes a space as %20
	static std::string Decode(const std::string& address)
	{
		std::string text;
		for (size_t i = 0; i < address.size(); i++)
		{
			const bool isCode = address[i] == '%' && i + 2 < address.size();
			text += isCode ? static_cast<char>(std::strtol(address.substr(i + 1, 2).c_str(), nullptr, 16)) : address[i];
			if (isCode) i += 2;
		}
		return text;
	}

	static bool IsPath(const std::string& text)
	{
		return text.starts_with("assets/") || text.starts_with("resources/");
	}

	// All paths in our own files begin with "assets" or "resources", and every string of a JSON file is between two quotes.
	// So nobody has to know what the fields mean
	static std::vector<std::string> FindPaths(const std::string& path)
	{
		const bool isModel = path.ends_with(".gltf");
		if (!isModel && !path.ends_with(".material") && !path.ends_with(".prefab") && !path.ends_with(".scene")) return {};

		std::ifstream stream(Paths::Resolve(path), std::ios::binary);
		const std::string text{ std::istreambuf_iterator<char>(stream), {} };
		std::vector<std::string> paths;
		std::string last;
		for (size_t begin = text.find('"'); begin != std::string::npos; begin = text.find('"', begin))
		{
			size_t end = ++begin;
			while (end < text.size() && text[end] != '"')
				end += text[end] == '\\' ? 2 : 1;  // A name can contain \"
			if (end >= text.size()) break;
			const bool isAddress = isModel && last == "uri" && text.compare(begin, 5, "data:") != 0;  // Its files are next to it
			last = text.substr(begin, std::min<size_t>(end - begin, 512));
			begin = end + 1;
			const std::string found = isAddress ? GetFolder(path) + "/" + Decode(last) : !isModel && IsPath(last) ? GetFile(last) : "";
			if (const std::string clean = found.empty() ? "" : Paths::Clean(found); !clean.empty())
				paths.push_back(clean);
		}
		std::sort(paths.begin(), paths.end());
		paths.erase(std::unique(paths.begin(), paths.end()), paths.end());
		return paths;
	}

	const AssetFiles::File& AssetFiles::Read(const std::string& path)
	{
		std::error_code error;
		File file;
		const fs::path place = Paths::Resolve(path);
		if (const auto time = fs::last_write_time(place, error); !error)
		{
			file.Time = time;
			file.Size = fs::file_size(place, error);
		}
		File& known = m_Known[path];
		if (known.Time != file.Time || known.Size != file.Size)
		{
			file.Uses = FindPaths(path);
			known = std::move(file);
		}
		return known;
	}

	FilesBehind AssetFiles::Look(const std::string& id)
	{
		// The list grows while we go through it. Nothing gets into it twice, so a circle ends
		FilesBehind result{ { GetFile(id) }, "", fs::file_time_type::min() };
		for (size_t i = 0; i < result.Files.size(); i++)
		{
			const File& file = Read(result.Files[i]);
			result.Stamp += result.Files[i] + " " + std::to_string(file.Time.time_since_epoch().count()) + " " + std::to_string(file.Size) + "\n";
			result.Newest = std::max(result.Newest, file.Time);
			for (const std::string& path : file.Uses)
				if (std::find(result.Files.begin(), result.Files.end(), path) == result.Files.end())
					result.Files.push_back(path);
		}
		return result;
	}
}
```

We do not parse the JSON. All that counts is what stands between two quotes, and whether it looks like a path. So the function also works for a component that you invent next year.

`Look()` begins with the asset itself, and adds what each file uses to the end of the list, while it walks through the same list. The list becomes longer until nothing new comes. A path that is already in it is not added again. This keeps the list short, and it is also what ends the search if two prefabs use each other.

`Read()` remembers the paths of each file with its time and size, so a text is read only once. The question comes every second.

**Update `Editor/CMakeLists.txt`:**

```diff

 # What the editor knows, without any UI (Chapter 67b). The tests use it too, and they have no window
 add_library(EditorCore STATIC
+    src/Core/AssetFiles.cpp
+    src/Core/AssetFiles.h
     src/Core/AssetList.cpp
     src/Core/AssetList.h
     src/Core/AssetPlacing.cpp
```

**Update `Tests/src/ThumbnailTests.cpp`:**

```diff
 // Tests/src/ThumbnailTests.cpp
-// Chapter 72c: Thumbnails — images without OpenGL.
+// Chapter 72c: Thumbnails — images without OpenGL, and the files behind an asset.

 #include <doctest.h>
+
+#include <Core/AssetFiles.h>

 #include <VizEngine/Core/Image.h>
 #include <VizEngine/Core/Paths.h>

+#include <chrono>
 #include <filesystem>
 #include <fstream>
 #include <string>
...

 namespace fs = std::filesystem;
 using namespace VizEngine;
+using namespace Editor;

 struct ThumbnailFixture
 {
...
 	{
 		std::ofstream(Folder / fs::path(std::u8string(path.begin(), path.end())), std::ios::binary) << text;
 	}
+	void SetAge(const fs::path& file, int minutes) const
+	{
+		fs::last_write_time(file, fs::file_time_type::clock::now() - std::chrono::minutes(minutes));
+	}
 };
+
+using Texts = std::vector<std::string>;
+
+// ----- Images -----

 static Image MakeImage(int width, int height)
 {
...
 	CHECK(night.Pixels[12] > night.Pixels[4]);
 	CHECK(night.Pixels[3] == 255);
 }
+
+// ----- What an asset is made from -----
+
+TEST_CASE_FIXTURE(ThumbnailFixture, "The files behind an asset, and behind those")
+{
+	Write("assets/a.png", "1");
+	Write("assets/wall.material", R"({ "Name": "5\" wide", "baseColorTexture": "assets/a.png" })");
+	Write("assets/my models/box.gltf", R"({ "buffers": [{ "uri": "box%20data.bin" }], "images": [{ "uri" : "data:image/png;base64,AAAA" }, { "uri": "../a.png" }] })");
+	Write("assets/my models/box data.bin", "1");
+	Write("assets/house.prefab", R"({ "Mesh": "assets/my models/box.gltf#mesh/0", "Material": "assets/wall.material", "Name": "no/path.png" })");
+
+	AssetFiles files;
+	CHECK(files.Look("assets/a.png").Files == Texts{ "assets/a.png" });
+	CHECK(files.Look("assets/wall.material").Files == Texts{ "assets/wall.material", "assets/a.png" });
+	const Texts model = { "assets/my models/box.gltf", "assets/a.png", "assets/my models/box data.bin" };
+	CHECK(files.Look("assets/my models/box.gltf").Files == model);
+	CHECK(files.Look("assets/my models/box.gltf#mesh/0").Files == model);
+	CHECK(files.Look("assets/house.prefab").Files == Texts{ "assets/house.prefab", "assets/my models/box.gltf", "assets/wall.material", "assets/a.png", "assets/my models/box data.bin" });
+}
+
+TEST_CASE_FIXTURE(ThumbnailFixture, "Two files that use each other do not keep us busy forever")
+{
+	Write("assets/a.prefab", R"({ "Prefab": "assets/b.prefab" })");
+	Write("assets/b.prefab", R"({ "Prefab": "assets/a.prefab" })");
+	CHECK(AssetFiles().Look("assets/a.prefab").Files == Texts{ "assets/a.prefab", "assets/b.prefab" });
+}
+
+TEST_CASE_FIXTURE(ThumbnailFixture, "The stamp changes with every file behind the asset")
+{
+	Write("assets/a.png", "1");
+	Write("assets/b.png", "1");
+	Write("assets/wall.material", R"({ "baseColorTexture": "assets/a.png" })");
+	SetAge(Folder / "assets/wall.material", 20);
+	SetAge(Folder / "assets/a.png", 10);
+
+	AssetFiles files;
+	const FilesBehind first = files.Look("assets/wall.material");
+	CHECK(files.Look("assets/wall.material").Stamp == first.Stamp);
+	CHECK(first.Newest == fs::last_write_time(Folder / "assets/a.png"));
+
+	SetAge(Folder / "assets/a.png", 5);
+	const FilesBehind second = files.Look("assets/wall.material");
+	CHECK(second.Stamp != first.Stamp);
+
+	// Another text, although we have read the file before
+	Write("assets/wall.material", R"({ "baseColorTexture": "assets/b.png", "a": 1 })");
+	CHECK(files.Look("assets/wall.material").Files.back() == "assets/b.png");
+
+	// A missing file has a stamp too, so that we notice when it comes
+	fs::remove(Folder / "assets/b.png");
+	const std::string missing = files.Look("assets/wall.material").Stamp;
+	Write("assets/b.png", "1");
+	CHECK(files.Look("assets/wall.material").Stamp != missing);
+}
```

---

## Step 3: The Folder

Three functions, and none of them knows a class of the editor. They get everything that they need, and so they can run in any thread:

**Create `Editor/src/Core/PictureFolder.h`:**

```cpp
// Editor/src/Core/PictureFolder.h
// Chapter 72c: Thumbnails — pictures of assets in a folder of the user. All functions can run in any thread.

#pragma once

#include <VizEngine/Core/Image.h>

#include <filesystem>
#include <string>

namespace Editor
{
	/**
	 * The name is made from everything that the picture depends on. So a picture that is too old has another name,
	 * and nobody finds it any more.
	 * @param stamp What the asset was like
	 */
	std::filesystem::path GetPictureFile(const std::filesystem::path& folder, const std::string& id, const std::string& stamp);

	/** A file that is broken goes away. */
	VizEngine::Image ReadPicture(const std::filesystem::path& file);

	void WritePicture(const std::filesystem::path& file, const VizEngine::Image& picture);
}
```

**Create `Editor/src/Core/PictureFolder.cpp`:**

```cpp
// Editor/src/Core/PictureFolder.cpp

#include "PictureFolder.h"
#include "AssetList.h"

#include <VizEngine/Core/Paths.h>

#include <cstdint>
#include <cstdio>
#include <random>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Image;
	using VizEngine::Paths;

	static constexpr const char* s_Version = "1";  // Another number when we make the pictures in another way

	fs::path GetPictureFile(const fs::path& folder, const std::string& id, const std::string& stamp)
	{
		// All projects share the folder, so the whole path counts. FNV-1a, because std::hash can be different in each program
		const std::string file = GetFile(id);
		uint64_t hash = 14695981039346656037ull;
		for (const char letter : Paths::ToUtf8(Paths::Resolve(file)) + id.substr(file.size()) + "\n" + s_Version + "\n" + stamp)
			hash = (hash ^ static_cast<unsigned char>(letter)) * 1099511628211ull;
		char name[32];
		std::snprintf(name, sizeof(name), "%016llx.png", static_cast<unsigned long long>(hash));
		return folder / name;
	}

	Image ReadPicture(const fs::path& file)
	{
		Image picture = Image::Read(file);
		std::error_code error;
		if (picture.IsEmpty())
			fs::remove(file, error);
		return picture;
	}

	void WritePicture(const fs::path& file, const Image& picture)
	{
		// A second editor can write the same one. Under its own name first, so that nobody reads one half of it
		std::error_code error;
		fs::create_directories(file.parent_path(), error);
		const fs::path temporary = file.parent_path() / (std::to_string(std::random_device{}()) + ".tmp");
		if (picture.Write(temporary))
			fs::rename(temporary, file, error);
		if (fs::exists(temporary, error))
			fs::remove(temporary, error);
	}
}
```

- **The whole path** is part of the name. Two projects can both have an `assets/wall.material`.
- **The version** is for us. If we change the light of the studio one day, we write "2", and all pictures are made again.
- **`std::hash` is not good enough here.** The standard only promises the same result within one run of the program. FNV-1a is five lines, and always the same.
- **First another name, then `rename()`.** Two editors can make the same picture at the same time. A file appears under its real name only when it is complete. We know this from **Chapter 55b**.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/MaterialEditing.h
     src/Core/Picking.cpp
     src/Core/Picking.h
+    src/Core/PictureFolder.cpp
+    src/Core/PictureFolder.h
     src/Core/PlayMode.cpp
     src/Core/PlayMode.h
     src/Core/Previews.cpp
```

**Update `Tests/src/ThumbnailTests.cpp`:**

```diff
 // Tests/src/ThumbnailTests.cpp
-// Chapter 72c: Thumbnails — images without OpenGL, and the files behind an asset.
+// Chapter 72c: Thumbnails — images without OpenGL, the files behind an asset, and the folder with the pictures.

 #include <doctest.h>

 #include <Core/AssetFiles.h>
+#include <Core/PictureFolder.h>

 #include <VizEngine/Core/Image.h>
 #include <VizEngine/Core/Paths.h>
...
 	Write("assets/b.png", "1");
 	CHECK(files.Look("assets/wall.material").Stamp != missing);
 }
+
+// ----- The folder -----
+
+TEST_CASE_FIXTURE(ThumbnailFixture, "A picture has another name when anything is different")
+{
+	const fs::path file = GetPictureFile(Folder, "assets/a.glb#mesh/1", "1");
+	CHECK(file.parent_path() == Folder);
+	CHECK(file == GetPictureFile(Folder, "assets/a.glb#mesh/1", "1"));
+	CHECK(file == GetPictureFile(Folder, "assets/other/../a.glb#mesh/1", "1"));
+	CHECK(file != GetPictureFile(Folder, "assets/a.glb#mesh/2", "1"));
+	CHECK(file != GetPictureFile(Folder, "assets/a.glb#mesh/1", "2"));
+
+	// Another project has other files with the same IDs
+	fs::create_directories(Folder / "second");
+	Write("Second.vizproject", R"({ "name": "Second", "assets": "second" })");
+	Write("second.json", R"({ "engine": "resources", "project": "Second.vizproject" })");
+	REQUIRE(Paths::Init(Folder / "second.json").empty());
+	CHECK(file != GetPictureFile(Folder, "assets/a.glb#mesh/1", "1"));
+}
+
+TEST_CASE_FIXTURE(ThumbnailFixture, "Pictures come back from the folder, and broken ones leave it")
+{
+	const fs::path file = Folder / "pictures/a.png";
+	WritePicture(file, MakeImage(2, 2));
+	WritePicture(file, MakeImage(3, 3));
+	CHECK(std::distance(fs::directory_iterator(Folder / "pictures"), fs::directory_iterator()) == 1);
+	CHECK(ReadPicture(file).Width == 3);
+
+	Write("pictures/b.png", "no picture");
+	CHECK(ReadPicture(Folder / "pictures/b.png").IsEmpty());
+	CHECK_FALSE(fs::exists(Folder / "pictures/b.png"));
+}
```

---

## Step 4: Threads

The pictures become larger, 512 x 512 instead of 256. You will see why in Step 6.

**Update `Editor/src/Core/Studio.h`:**

```diff

 namespace Editor
 {
+	inline constexpr int PictureSize = 512;  // Pixels of the longer side, for all pictures of assets (Chapter 72c)
+
 	/** Where we look from, in degrees. 0 and 0: at the front. */
 	struct StudioAngle
 	{
```

**Update `Editor/src/Core/Studio.cpp`:**

```diff
 	using VizEngine::Engine;
 	using VizEngine::Scene;

-	static constexpr int s_Size = 256;        // Pixels
 	static constexpr float s_Radius = 10.0f;  // The shadow map reaches 15 m to each side (Chapter 62)
 	static constexpr float s_ViewAngle = 30.0f;

...
 		if (!m_Scene)
 		{
 			m_Scene = &Engine::Get().AddScene("Studio");
-			m_View = &Engine::Get().AddView("Studio", s_Size, s_Size, m_Scene);
+			m_View = &Engine::Get().AddView("Studio", PictureSize, PictureSize, m_Scene);
 			m_Sky = CreateSky();
 		}
 		Clear();
```

A model can contain textures. They are not in a file of their own, but the model is loaded anyway when the browser lists its parts. So we take the pixels from the loaded texture:

**Update `Editor/src/Core/AssetList.h`:**

```diff

 #include <future>
 #include <map>
+#include <memory>
 #include <set>
 #include <string>
 #include <vector>
+
+namespace VizEngine { class Texture; }

 namespace Editor
 {
...
 	/** The meshes, materials and textures of a model. */
 	std::vector<AssetItem> ListParts(const std::string& model);

+	/** The texture of an ID such as "assets/a.glb#texture/2", also for looking at it only (Chapter 72c). Null if there is none. */
+	std::shared_ptr<VizEngine::Texture> GetModelTexture(const std::string& id);
+
 	/** For the tree: the folders in each folder. */
 	std::map<std::string, std::vector<std::string>> GetSubfolders(const ProjectFiles& files);
 }
```

**Update `Editor/src/Core/AssetList.cpp`:**

```diff
 		return parts;
 	}

+	std::shared_ptr<VizEngine::Texture> GetModelTexture(const std::string& id)
+	{
+		const std::string file = GetFile(id);
+		const auto model = Assets::GetModel(file);
+		if (!model) return nullptr;
+		// As it is in the memory. Assets::GetTexture() would show a pink one if there is none for this use
+		for (const VizEngine::TextureUse use : { VizEngine::TextureUse::Color, VizEngine::TextureUse::Data })
+		{
+			const auto& textures = model->GetTextures(use);
+			for (size_t i = 0; i < textures.size(); i++)
+				if (textures[i] && id == file + "#texture/" + std::to_string(i)) return textures[i];
+		}
+		return nullptr;
+	}
+
 	std::vector<AssetItem> ListItems(const ProjectFiles& files, const AssetQuery& query)
 	{
 		std::vector<AssetItem> items;
```

Now the heart of the chapter:

**Update `Editor/src/Core/Previews.h`:**

```diff

 #pragma once

+#include "AssetFiles.h"
 #include "AssetList.h"
 #include "Studio.h"

 #include <VizEngine/Core/FieldFile.h>
+#include <VizEngine/Core/Image.h>

 #include <filesystem>
 #include <functional>
+#include <future>
 #include <map>
 #include <memory>
 #include <string>
...
 		/** Somebody sees this asset right now. @return Null if it has no picture yet. An old one is better than none */
 		const Entry* Want(const std::string& id, double time);

-		/** Finds out what is missing or too old, of all that somebody has wanted in this frame. @param getStamp What an asset looks like now */
+		/**
+		 * Finds out what is missing or too old, of all that somebody has wanted in this frame.
+		 * @param getStamp What an asset looks like now. Empty if nobody knows it yet. Then it does not wait
+		 */
 		void Check(const std::function<std::string(const std::string& id)>& getStamp);
+		const std::vector<std::string>& GetWanted() const { return m_Wanted; }
 		void EndFrame() { m_Wanted.clear(); }

 		/** What Check() has found, in the order in which it was wanted. */
 		const std::vector<std::string>& GetWaiting() const { return m_Waiting; }
-		void ClearWaiting() { m_Waiting.clear(); }

 		/** Also ends the waiting. */
 		void Set(const std::string& id, Entry entry);

-		/** Forgets the ones that nobody has seen for the longest time. */
-		void Shrink(size_t count);
+		/** Forgets the ones that nobody has seen for the longest time. Never one that is visible, or it would come again at once. */
+		void Shrink(size_t count, double time);

 		size_t GetCount() const { return m_Entries.size(); }

...
 	{
 		bool Show = true;
 		glm::vec3 Background{ 0.07f };
+		// Chapter 72c
+		bool Keep = true;          // In a folder, for the next start
 	};

 	class Previews
...
 		PreviewOptions Options;
 		PreviewAngles Angles;

-		explicit Previews(std::filesystem::path angles) : Angles(std::move(angles)) {}
+		/** @param folder For the pictures of all projects (Chapter 72c) */
+		Previews(std::filesystem::path angles, std::filesystem::path folder) : Angles(std::move(angles)), m_Folder(std::move(folder)) {}

 		static bool CanShow(AssetKind kind);
+		static bool CanTurn(AssetKind kind);  // What the studio shows (Chapter 72c)

 		/** Once per frame for each asset that is visible. Null: no picture, or not yet. The first row is the lowest one. */
 		const VizEngine::Texture* Get(const std::string& id, double time);
...
 		 */
 		void Update(double time, bool hasInput, bool canLoad);

-		bool IsWorking() const { return m_IsQuiet && !m_List.GetWaiting().empty(); }
+		bool IsWorking() const { return !m_Reading.empty() || (m_IsQuiet && !m_Next.empty()); }
 		size_t CountWaiting() const { return m_List.GetWaiting().size(); }

 		// One asset can be turned, and its picture follows in each frame
...
 		void StopTurning(double time);
 		const std::string& GetTurned() const { return m_Turned; }

+		// Chapter 72c
+		/** Null if nobody has wanted a picture of it, or not yet. */
+		const FilesBehind* GetFiles(const std::string& id) const;
+
 	private:
 		std::string GetStamp(const std::string& id) const;
 		void Take(const std::string& id, double time);
 		void MakeNext(double time);
+
+		// Chapter 72c
+		struct Reading
+		{
+			std::string Stamp;
+			std::future<VizEngine::Image> Picture;
+			bool IsNew = false;  // Not from the folder
+		};
+		void Show(const std::string& id, const std::string& stamp, VizEngine::Image picture, double time);
+		void Keep(const std::string& id, const std::string& stamp, const VizEngine::Image& picture);
+		void ReadMaterials(double time);
+		void CheckFiles(double time);
+		void StartReading();
+		void FinishReading(double time);

 		Studio m_Studio;
 		PreviewList m_List;
...

 		std::map<std::string, std::string> m_Materials;  // Files with values that nobody has saved yet
 		double m_LastInput = 0.0;
-		double m_NextCheck = 0.0;
+		double m_NextMaterials = 0.0;
 		bool m_IsQuiet = false;
 		bool m_HasLoaded = false;
+		std::string m_Next;       // For the main thread, as soon as it is quiet
+
+		// Chapter 72c
+		std::filesystem::path m_Folder;
+		const std::filesystem::file_time_type m_Start = std::filesystem::file_time_type::clock::now();
+		std::map<std::string, FilesBehind> m_Files;      // Of the assets that somebody sees
+		double m_NextCheck = 0.0;
+
+		// The destructor of a future waits for its thread, so they come last
+		AssetFiles m_AssetFiles;                         // Belongs to the thread of m_Checking
+		std::future<std::map<std::string, FilesBehind>> m_Checking;
+		std::map<std::string, Reading> m_Reading;
+		std::vector<std::future<void>> m_Writing;
 	};
 }
```

**Update `Editor/src/Core/Previews.cpp`:**

```diff
 // Editor/src/Core/Previews.cpp

 #include "Previews.h"
+#include "PictureFolder.h"

 #include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/Paths.h>

 #include <algorithm>
+#include <chrono>
 #include <cmath>
 #include <utility>
+
+namespace fs = std::filesystem;

 namespace Editor
 {
 	using VizEngine::Assets;
+	using VizEngine::Image;

 	static constexpr double s_Pause = 0.3;       // Seconds without mouse and keys
-	static constexpr size_t s_MaxPictures = 300; // 0.35 MB each
+	static constexpr size_t s_MaxPictures = 100; // 1.4 MB each
+	static constexpr size_t s_MaxThreads = 4;    // For reading (Chapter 72c)

 	// =========================================================================
 	// The List
...
 		for (const std::string& id : m_Wanted)
 		{
 			const auto found = m_Entries.find(id);
-			if (found == m_Entries.end() || found->second.Stamp != getStamp(id))
+			const std::string stamp = getStamp(id);
+			if (!stamp.empty() && (found == m_Entries.end() || found->second.Stamp != stamp))
 				m_Waiting.push_back(id);
 		}
 	}
...
 		m_Entries[id] = std::move(entry);
 	}

-	void PreviewList::Shrink(size_t count)
+	void PreviewList::Shrink(size_t count, double time)
 	{
 		while (m_Entries.size() > count)
-			m_Entries.erase(std::min_element(m_Entries.begin(), m_Entries.end(),
-				[](const auto& a, const auto& b) { return a.second.LastSeen < b.second.LastSeen; }));
+		{
+			const auto oldest = std::min_element(m_Entries.begin(), m_Entries.end(),
+				[](const auto& a, const auto& b) { return a.second.LastSeen < b.second.LastSeen; });
+			if (oldest->second.LastSeen >= time) return;
+			m_Entries.erase(oldest);
+		}
 	}

 	// =========================================================================
...

 	bool Previews::CanShow(AssetKind kind)
 	{
+		return CanTurn(kind) || kind == AssetKind::Texture || kind == AssetKind::Sky;
+	}
+
+	bool Previews::CanTurn(AssetKind kind)
+	{
 		return kind == AssetKind::Model || kind == AssetKind::Prefab || kind == AssetKind::Mesh || kind == AssetKind::Material;
 	}

 	const VizEngine::Texture* Previews::Get(const std::string& id, double time)
 	{
 		if (!Options.Show) return nullptr;
+		const PreviewList::Entry* entry = m_List.Want(id, time);
 		if (id == m_Turned && m_Studio.IsFilled() && m_Drawn == id)
 			return m_Studio.GetPicture().get();
-		const PreviewList::Entry* entry = m_List.Want(id, time);
 		return entry ? entry->Picture.get() : nullptr;
 	}

...

 	std::string Previews::GetStamp(const std::string& id) const
 	{
-		std::error_code error;
-		const std::string file = GetFile(id);
-		const auto time = std::filesystem::last_write_time(VizEngine::Paths::Resolve(file), error);
+		const AssetKind kind = GetAssetKind(id);
+		const FilesBehind* files = GetFiles(id);
+		if (!files) return "";  // A thread finds it out
+		std::string stamp = files->Stamp;
+		if (!CanTurn(kind)) return stamp;
+
 		const StudioAngle angle = id == m_Turned ? m_TurnedAngle : Angles.Get(id);
-		std::string stamp = std::to_string(error ? 0 : time.time_since_epoch().count());
 		for (const float value : { angle.Yaw, angle.Pitch, Options.Background.x, Options.Background.y, Options.Background.z })
-			stamp += " " + std::to_string(value);
-		const auto values = m_Materials.find(file);
-		return values != m_Materials.end() ? stamp + values->second : stamp;
+			stamp += std::to_string(value) + " ";
+		for (const auto& [file, values] : m_Materials)
+			if (std::find(files->Files.begin(), files->Files.end(), file) != files->Files.end()) stamp += values;
+		return stamp;
 	}

 	// The picture of the view belongs to the next asset soon, so this one gets a texture of its own
...
 	{
 		const auto& picture = m_Studio.GetPicture();
 		if (!m_Studio.IsFilled() || !picture) return;
-		const std::vector<unsigned char> pixels = picture->ReadPixels();
-		m_List.Set(id, { std::make_shared<VizEngine::Texture>(pixels.data(), picture->GetWidth(), picture->GetHeight()), GetStamp(id), false, time });
-		m_List.Shrink(s_MaxPictures);
+		Image image{ picture->GetWidth(), picture->GetHeight(), picture->ReadPixels() };
+		image.Flip();
+		const std::string stamp = GetStamp(id);
+
+		// Models are not loaded again when their file changes (Chapter 57). So only what is older than this program is
+		// surely what we see. Nobody has saved the values in m_Materials
+		const FilesBehind* files = GetFiles(id);
+		const bool isUnsaved = files && std::any_of(files->Files.begin(), files->Files.end(), [this](const std::string& file) { return m_Materials.contains(file); });
+		if (files && files->Newest < m_Start && !isUnsaved)
+			Keep(id, stamp, image);
+		Show(id, stamp, std::move(image), time);
 	}

 	void Previews::Update(double time, bool hasInput, bool canLoad)
 	{
 		if (hasInput)
 		{
-			// Somebody may see something else after this, or change a material
+			// Somebody may change a material
 			m_LastInput = time;
-			m_NextCheck = 0.0;
-			m_List.ClearWaiting();
+			m_NextMaterials = 0.0;
 		}
 		m_IsQuiet = canLoad && time - m_LastInput >= s_Pause;
 		m_Studio.Background = Options.Background;
+
+		// First what is done, with the stamps of the last frame
+		if (m_Turned.empty() && !m_Drawn.empty())
+			Take(std::exchange(m_Drawn, {}), time);
+		FinishReading(time);
+
+		ReadMaterials(time);
+		CheckFiles(time);
+		m_List.Check([this](const std::string& id) { return GetStamp(id); });
+		StartReading();

 		if (!m_Turned.empty())
 		{
...
 		}
 		else
 		{
-			if (!m_Drawn.empty())
-				Take(std::exchange(m_Drawn, {}), time);
-			if (m_IsQuiet)
+			if (m_IsQuiet && !m_Next.empty())
 				MakeNext(time);
 			if (m_Drawn.empty())
 				m_Studio.Clear();

 			// Only the pictures needed them. Many models would fill the memory. But a material that no object
 			// uses would also lose its unsaved values
-			if (m_IsQuiet && m_List.GetWaiting().empty() && m_Drawn.empty() && m_Materials.empty() && std::exchange(m_HasLoaded, false))
+			if (m_IsQuiet && m_Next.empty() && m_Drawn.empty() && m_Materials.empty() && std::exchange(m_HasLoaded, false))
 				Assets::RemoveUnused();
 		}
 		m_List.EndFrame();
 	}

+	void Previews::ReadMaterials(double time)
+	{
+		if (!m_IsQuiet || time < m_NextMaterials) return;
+		m_NextMaterials = time + 1.0;
+		m_Materials.clear();
+		for (const std::string& path : Assets::GetChangedMaterials())
+			m_Materials[path] = Assets::GetMaterialTexts()[path];
+	}
+
 	void Previews::MakeNext(double time)
 	{
-		if (m_List.GetWaiting().empty())
-		{
-			// Files change too
-			if (time < m_NextCheck) return;
-			m_NextCheck = time + 1.0;
-			m_Materials.clear();
-			for (const std::string& path : Assets::GetChangedMaterials())
-				m_Materials[path] = Assets::GetMaterialTexts()[path];
-			m_List.Check([this](const std::string& id) { return GetStamp(id); });
-			if (m_List.GetWaiting().empty()) return;
-		}
-
-		const std::string id = m_List.GetWaiting().front();
+		const std::string id = m_Next;
+		if (GetAssetKind(id) == AssetKind::Texture)
+		{
+			// Inside a model, which is loaded already (Chapter 72c). Only OpenGL has the pixels
+			const auto texture = GetModelTexture(id);
+			Image image;
+			if (texture)
+				image = { texture->GetWidth(), texture->GetHeight(), texture->ReadPixels() };
+			m_Reading[id] = { GetStamp(id), std::async(std::launch::async, [image = std::move(image)]() mutable { image.Shrink(PictureSize); return image; }), true };
+			return;
+		}
 		m_HasLoaded = true;
 		if (m_Studio.Fill(id).empty() && m_Studio.Look(Angles.Get(id)))
 			m_Drawn = id;
 		else
-			m_List.Set(id, { nullptr, GetStamp(id), true, time });  // Again only after a change of the file
+			Show(id, GetStamp(id), {}, time);  // Again only after a change of the file
+	}
+
+	// =========================================================================
+	// Threads and Files (Chapter 72c)
+	// =========================================================================
+
+	template <typename T>
+	static bool IsReady(const std::future<T>& result)
+	{
+		return result.valid() && result.wait_for(std::chrono::seconds(0)) == std::future_status::ready;
+	}
+
+	const FilesBehind* Previews::GetFiles(const std::string& id) const
+	{
+		const auto found = m_Files.find(id);
+		return found != m_Files.end() ? &found->second : nullptr;
+	}
+
+	void Previews::Show(const std::string& id, const std::string& stamp, Image picture, double time)
+	{
+		std::shared_ptr<VizEngine::Texture> texture;
+		if (!picture.IsEmpty())
+		{
+			picture.Flip();
+			texture = std::make_shared<VizEngine::Texture>(picture.Pixels.data(), picture.Width, picture.Height);
+		}
+		m_List.Set(id, { texture, stamp, !texture, time });
+		m_List.Shrink(s_MaxPictures, time);
+	}
+
+	void Previews::Keep(const std::string& id, const std::string& stamp, const Image& picture)
+	{
+		if (!Options.Keep || m_Folder.empty() || picture.IsEmpty()) return;
+		std::erase_if(m_Writing, [](const std::future<void>& writing) { return IsReady(writing); });
+		m_Writing.push_back(std::async(std::launch::async, WritePicture, GetPictureFile(m_Folder, id, stamp), picture));
+	}
+
+	// Finds out which files are behind the assets that somebody sees, and whether they have changed
+	void Previews::CheckFiles(double time)
+	{
+		if (m_Checking.valid())
+		{
+			if (!IsReady(m_Checking)) return;
+			m_Files = m_Checking.get();
+			m_NextCheck = time + 1.0;
+		}
+		const std::vector<std::string>& ids = m_List.GetWanted();
+		const bool hasNew = std::any_of(ids.begin(), ids.end(), [this](const std::string& id) { return !m_Files.contains(id); });
+		if (!hasNew && (ids.empty() || time < m_NextCheck)) return;
+		m_Checking = std::async(std::launch::async, [this, ids]
+		{
+			std::map<std::string, FilesBehind> files;
+			for (const std::string& id : ids) files[id] = m_AssetFiles.Look(id);
+			return files;
+		});
+	}
+
+	// Gives the waiting assets to threads. The first one that needs OpenGL is left for MakeNext()
+	void Previews::StartReading()
+	{
+		m_Next.clear();
+		for (const std::string& id : m_List.GetWaiting())
+		{
+			if (id == m_Turned || m_Reading.contains(id)) continue;
+			const AssetKind kind = GetAssetKind(id);
+			const std::string stamp = GetStamp(id), file = GetFile(id);
+			const fs::path kept = Options.Keep && !m_Folder.empty() ? GetPictureFile(m_Folder, id, stamp) : fs::path();
+			std::error_code error;
+			const bool isKept = !kept.empty() && fs::exists(kept, error);
+			if (isKept || (id == file && (kind == AssetKind::Texture || kind == AssetKind::Sky)))
+			{
+				if (m_Reading.size() < s_MaxThreads)
+					m_Reading[id] = { stamp, isKept ? std::async(std::launch::async, ReadPicture, kept)
+						: std::async(std::launch::async, VizEngine::Image::Read, VizEngine::Paths::Resolve(file), PictureSize), !isKept };
+			}
+			else if (m_Next.empty())
+			{
+				// The engine reads a new file up to half a second after us (Chapter 57)
+				const auto age = fs::file_time_type::clock::now() - GetFiles(id)->Newest;
+				if (age < std::chrono::seconds(0) || age > std::chrono::seconds(1))
+					m_Next = id;
+			}
+		}
+	}
+
+	void Previews::FinishReading(double time)
+	{
+		for (auto i = m_Reading.begin(); i != m_Reading.end();)
+		{
+			auto& [id, reading] = *i;
+			if (!IsReady(reading.Picture))
+			{
+				++i;
+				continue;
+			}
+			Image picture = reading.Picture.get();
+			if (reading.IsNew)
+				Keep(id, reading.Stamp, picture);
+			if (reading.IsNew || !picture.IsEmpty())  // A broken one from the folder is gone now, so we make it again
+				Show(id, reading.Stamp, std::move(picture), time);
+			i = m_Reading.erase(i);
+		}
 	}

 	// =========================================================================
```

This is a lot of code, so let us follow `Update()` from top to bottom:

1. **`Take()` and `FinishReading()`** collect what was finished since the last frame. Only here do pixels become textures.
2. **`ReadMaterials()`** asks for unsaved values, as before.
3. **`CheckFiles()`** lets a thread look at the files of all visible assets, once per second, or at once if a new asset is visible.
4. **`m_List.Check()`** compares the stamps. It runs in each frame now, because it does not touch the disk any more. An asset without a stamp has to wait for the thread.
5. **`StartReading()`** gives the work to at most four threads. What needs the studio is left in `m_Next`.
6. **`MakeNext()`** is the old way, for one asset, and only in a quiet moment.

We start each thread with `std::async`, as in **Chapter 72**, and look at its `future` once per frame. No data is shared: a thread gets copies, and gives back an image. So there is no lock.

Only `m_AssetFiles` belongs to a thread for a longer time. There is never more than one check at a time, and the main thread does not touch it. The order of the last members matters for that. C++ destroys them from bottom to top, and the destructor of such a `future` waits for its thread. So all threads are done before the things go that they use.

### When a picture must not be kept

`Take()` writes a picture only if it is surely true:

- **Unsaved values.** You drag a color, and the picture follows. But the file still has the old color. The next start would show something that was never saved.
- **A file that is newer than the program.** The engine does not load a model again when its file changes (**Chapter 57**). The studio would photograph the old model, and we would keep it under the name of the new one. We still show the picture, but we do not write it.

There is a similar trap with a material that you change in a text editor. Our check can see the new file before the engine has loaded it, which takes up to half a second. So a file has to be one second old before the studio opens.

`PreviewList::Shrink()` has got a condition too. On a large screen with small tiles, more than 100 assets are visible at once. Without the condition, the picture of a visible asset would go, come back in the next frame, and push out another one, forever.

**Update `Editor/src/Panels/AssetPanel.h`:**

```diff
 	{
 	public:
 		AssetOptions Options;
-		Previews Pictures{ VizEngine::Paths::GetUserFile(".angles.json") };  // Chapter 72b
+		Previews Pictures{ VizEngine::Paths::GetUserFile(".angles.json"), VizEngine::Paths::GetUserFile(".pictures") };  // Chapter 72b

 		static constexpr const char* Name = "Assets";

```

**Update `Editor/src/Panels/AssetPanel.cpp`:**

```diff
 #include <VizEngine/Engine.h>
 #include <VizEngine/GUI/Inspector.h>
 #include <VizEngine/GUI/UIManager.h>
+#include <VizEngine/OpenGL/Texture.h>

 #include <imgui.h>
 #include <imgui_internal.h>  // Rectangles
...
 		const bool canShow = Previews::CanShow(item.Kind);
 		if (const VizEngine::Texture* picture = canShow ? Pictures.Get(item.ID, ImGui::GetTime()) : nullptr)
 		{
-			const float side = std::min(size.x, size.y);
-			const ImVec2 place = corner + 0.5f * (size - ImVec2(side, side));
+			// As large as possible. A texture can be wide or high (Chapter 72c)
+			const ImVec2 pixels(static_cast<float>(picture->GetWidth()), static_cast<float>(picture->GetHeight()));
+			const ImVec2 area = pixels * std::min(size.x / pixels.x, size.y / pixels.y);
+			const ImVec2 place = corner + 0.5f * (size - area);
 			// OpenGL has the lowest row first
-			list->AddImageRounded(static_cast<ImTextureID>(picture->GetID()), place, place + ImVec2(side, side), ImVec2(0.0f, 1.0f), ImVec2(1.0f, 0.0f),
+			list->AddImageRounded(static_cast<ImTextureID>(picture->GetID()), place, place + area, ImVec2(0.0f, 1.0f), ImVec2(1.0f, 0.0f),
 				IM_COL32_WHITE, ImGui::GetStyle().FrameRounding);
 			return;
 		}
...
 		if (item->Kind == AssetKind::Folder && ImGui::MenuItem(m_Places.IsFavorite(item->ID) ? "Remove from the Favorites" : "Add to the Favorites"))
 			m_Places.SwitchFavorite(item->ID);
 		// Chapter 72b
-		if (Options.Tiles && Pictures.Options.Show && Previews::CanShow(item->Kind))
+		if (Options.Tiles && Pictures.Options.Show && Previews::CanTurn(item->Kind))
 		{
 			if (ImGui::MenuItem("Turn the Picture"))
 				m_Next = [this, id = item->ID, time = ImGui::GetTime()] { Pictures.StartTurning(id, time); };
...
 			.Field("Other Files", &AssetOptions::ShowOthers).Help("Also files that the engine does not know");
 		// Chapter 72b
 		file.AddGroup("Previews", Pictures.Options)
-			.Field("Pictures", &PreviewOptions::Show).Help("Pictures of models, prefabs and materials. Making them loads the files")
-			.Color("Background of the Pictures", &PreviewOptions::Background);
+			.Field("Pictures", &PreviewOptions::Show).Help("Pictures instead of icons. For models, prefabs and materials, the editor has to load the files once")
+			.Color("Background of the Pictures", &PreviewOptions::Background)
+			// Chapter 72c
+			.Field("Keep Pictures", &PreviewOptions::Keep).Help("On the disk, so that they are there at once after the next start");
 	}
 }
```

Pictures are not always square now. A sky is twice as wide as it is high, so the tile asks for the size and fits the picture into its area. "Turn the Picture" is only there for what comes from the studio.

**Update `Tests/src/PreviewTests.cpp`:**

```diff
 	list.Set("b", { nullptr, "2", true, 0.0 });
 	CHECK(check({ "b" }).empty());
 	CHECK(list.Want("b", 0.0)->IsFaulty);
+
+	// Without a stamp, nobody knows yet whether the picture is old (Chapter 72c)
+	stamp = "";
+	CHECK(check({ "b", "c" }).empty());
 }

 TEST_CASE("The pictures that nobody has seen for the longest time go first")
...
 		list.Set(id, { nullptr, "", false, 1.0 });
 	list.Want("a", 2.0);
 	list.Want("c", 3.0);
-	list.Shrink(2);
+	list.Shrink(2, 9.0);
 	CHECK(list.GetCount() == 2);
 	CHECK(list.Want("b", 4.0) == nullptr);
 	CHECK(list.Want("a", 4.0) != nullptr);
+
+	// Both are visible now, so none of them goes (Chapter 72c)
+	list.Want("c", 4.0);
+	list.Shrink(1, 4.0);
+	CHECK(list.GetCount() == 2);
 }
```

Build it now, and search for `diff`. Then close the editor, open it again, and look into the folder `prefabs`.

---

## Step 5: Pictures of Scenes

A scene is too large for the studio. Which side of a street is the front? Only you know, and you tell us all the time: with the camera of the viewport. So we take a picture when you save. Godot does the same.

The view of the viewport itself is no good for it, because it shows the grid, the icons and the frame around the selected object. **Chapter 67** lets us add another view of the same scene. It needs a camera for one frame:

**Update `Editor/src/Core/Previews.h`:**

```diff
 	public:
 		struct Entry
 		{
-			std::shared_ptr<VizEngine::Texture> Picture;  // Null for a fault
+			std::shared_ptr<VizEngine::Texture> Picture;  // Null for a fault, and for a scene that nobody has saved yet
 			std::string Stamp;       // What it was made from. With another one, it is too old
 			bool IsFaulty = false;
 			double LastSeen = 0.0;
...
 		 */
 		void Update(double time, bool hasInput, bool canLoad);

-		bool IsWorking() const { return !m_Reading.empty() || (m_IsQuiet && !m_Next.empty()); }
+		bool IsWorking() const { return !m_Reading.empty() || !m_SavedScene.empty() || (m_IsQuiet && !m_Next.empty()); }
 		size_t CountWaiting() const { return m_List.GetWaiting().size(); }

 		// One asset can be turned, and its picture follows in each frame
...
 		const std::string& GetTurned() const { return m_Turned; }

 		// Chapter 72c
+		/** The next frame gives the picture of the scene that is open. @param camera For a square picture */
+		void TakeScene(const std::string& path, const VizEngine::Camera& camera);
+
 		/** Null if nobody has wanted a picture of it, or not yet. */
 		const FilesBehind* GetFiles(const std::string& id) const;

...
 		void Keep(const std::string& id, const std::string& stamp, const VizEngine::Image& picture);
 		void ReadMaterials(double time);
 		void CheckFiles(double time);
-		void StartReading();
+		void StartReading(double time);
 		void FinishReading(double time);
+		void FinishScene(double time);

 		Studio m_Studio;
 		PreviewList m_List;
...
 		const std::filesystem::file_time_type m_Start = std::filesystem::file_time_type::clock::now();
 		std::map<std::string, FilesBehind> m_Files;      // Of the assets that somebody sees
 		double m_NextCheck = 0.0;
+		std::string m_SavedScene;
+		VizEngine::RenderView* m_SceneView = nullptr;    // Only until the picture is there

 		// The destructor of a future waits for its thread, so they come last
 		AssetFiles m_AssetFiles;                         // Belongs to the thread of m_Checking
```

**Update `Editor/src/Core/Previews.cpp`:**

```diff

 #include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/Paths.h>
+#include <VizEngine/Engine.h>
+#include <VizEngine/Renderer/RenderView.h>

 #include <algorithm>
 #include <chrono>
...

 	bool Previews::CanShow(AssetKind kind)
 	{
-		return CanTurn(kind) || kind == AssetKind::Texture || kind == AssetKind::Sky;
+		return CanTurn(kind) || kind == AssetKind::Texture || kind == AssetKind::Sky || kind == AssetKind::Scene;
 	}

 	bool Previews::CanTurn(AssetKind kind)
...
 	std::string Previews::GetStamp(const std::string& id) const
 	{
 		const AssetKind kind = GetAssetKind(id);
+		if (kind == AssetKind::Scene) return "As it was saved";  // Until somebody saves it again
 		const FilesBehind* files = GetFiles(id);
 		if (!files) return "";  // A thread finds it out
 		std::string stamp = files->Stamp;
...
 		// First what is done, with the stamps of the last frame
 		if (m_Turned.empty() && !m_Drawn.empty())
 			Take(std::exchange(m_Drawn, {}), time);
+		FinishScene(time);
 		FinishReading(time);

 		ReadMaterials(time);
 		CheckFiles(time);
 		m_List.Check([this](const std::string& id) { return GetStamp(id); });
-		StartReading();
+		StartReading(time);

 		if (!m_Turned.empty())
 		{
...
 	}

 	// Gives the waiting assets to threads. The first one that needs OpenGL is left for MakeNext()
-	void Previews::StartReading()
+	void Previews::StartReading(double time)
 	{
 		m_Next.clear();
-		for (const std::string& id : m_List.GetWaiting())
+		const std::vector<std::string> waiting = m_List.GetWaiting();  // Set() changes the list
+		for (const std::string& id : waiting)
 		{
 			if (id == m_Turned || m_Reading.contains(id)) continue;
 			const AssetKind kind = GetAssetKind(id);
...
 					m_Reading[id] = { stamp, isKept ? std::async(std::launch::async, ReadPicture, kept)
 						: std::async(std::launch::async, VizEngine::Image::Read, VizEngine::Paths::Resolve(file), PictureSize), !isKept };
 			}
+			else if (kind == AssetKind::Scene)
+				m_List.Set(id, { nullptr, stamp, false, time });
 			else if (m_Next.empty())
 			{
 				// The engine reads a new file up to half a second after us (Chapter 57)
...
 		}
 	}

+	void Previews::TakeScene(const std::string& path, const VizEngine::Camera& camera)
+	{
+		if (!Options.Show) return;
+		if (!m_SceneView)
+			m_SceneView = &VizEngine::Engine::Get().AddView("Saved Scene", PictureSize, PictureSize);
+		m_SceneView->ActiveCamera = camera;
+		m_SavedScene = path;
+	}
+
+	void Previews::FinishScene(double time)
+	{
+		if (!m_SceneView || m_SceneView->ActiveCamera) return;  // The engine takes the camera when it draws
+		if (const auto& picture = m_SceneView->Picture)
+		{
+			Image image{ picture->GetWidth(), picture->GetHeight(), picture->ReadPixels() };
+			image.Flip();
+			Keep(m_SavedScene, GetStamp(m_SavedScene), image);
+			Show(m_SavedScene, GetStamp(m_SavedScene), std::move(image), time);
+		}
+		VizEngine::Engine::Get().RemoveView(*std::exchange(m_SceneView, nullptr));
+		m_SavedScene.clear();
+	}
+
 	// =========================================================================
 	// Turning
 	// =========================================================================
```

The engine takes the camera out of a view when it has drawn it. So `FinishScene()` only has to wait until the camera is gone. After this, the view goes too, and gives its textures back.

The stamp of a scene is always the same text. No file and no angle is in it: the picture shows how you left the scene, and stays until you save again. A scene that was never saved with this editor has no picture. This is no fault, so it keeps the colored icon.

**Update `Editor/src/SceneFiles.h`:**

```diff
 	{
 	public:
 		explicit SceneFiles(Selection& selection);
+
+		std::function<void(const std::string& path)> OnSaved;  // Chapter 72c

 		void AddCommands(std::vector<Command>& commands);
 		void OnSceneLoaded();
...
 		bool m_IsSame = false;     // The game was built again, and the scene comes back as it was

 		std::function<void()> m_Next;  // What the user wanted to do, before the question came
+		bool m_IsNextDue = false;      // Chapter 72c
 		std::string m_Opening;         // Empty as soon as the scene is there
 		std::string m_Wanted;          // From another panel. Draw() asks and opens it (Chapter 72)
 		bool m_CanQuit = false;
```

**Update `Editor/src/SceneFiles.cpp`:**

```diff
 		}
 		if (m_Document.Save(path))
 		{
-			RunNext();
+			if (OnSaved)
+				OnSaved(path);
+			m_IsNextDue = true;  // Not at once. The next frame still needs this scene for its picture (Chapter 72c)
 			return;
 		}
 		ShowMessage("Not everything could be written. The console says why.");
...
 		if (!m_Opening.empty())
 			ShowMessage(std::exchange(m_Opening, "") + " cannot be loaded. The console says why.");
 		m_IsUnsaved = m_IsSame = false;
+		if (std::exchange(m_IsNextDue, false))
+			RunNext();
 		if (const std::string wanted = std::exchange(m_Wanted, ""); !wanted.empty())  // Chapter 72
 			WhenSaved([this, wanted] { Open(wanted); });

```

`m_IsNextDue` is the interesting part. You open another scene, the editor asks "Save the changes?", and you say yes. Until now, it saved and opened the other scene at once. The next frame would show the new scene, and its picture would be kept for the old one. Now what follows waits for one frame.

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff

 		// Chapter 67e
 		const CameraPlace& GetCameraPlace() const { return m_Camera.Place; }
+		VizEngine::Camera GetCamera(float ratio) const { return m_Camera.GetCamera(ratio); }  // Chapter 72c
 		void SetScenePath(const std::string& path) { m_ScenePath = path; }  // After saving. The camera stays

 	private:
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Assets.AddToScene = [this](const std::vector<std::string>& ids) { m_Entities.Add(ids); };
 		m_Hierarchy.AddAssets = [this](const std::vector<std::string>& ids, entt::entity parent, entt::entity before) { m_Entities.Add(ids, parent, before); };
 		m_Viewport.OnDropped = [this](const EditResult& result) { m_Entities.Show(result); };
+		m_SceneFiles.OnSaved = [this](const std::string& path) { m_Assets.Pictures.TakeScene(path, m_Viewport.GetCamera(1.0f)); };  // Chapter 72c
 		m_Entities.ShowAsset = m_Inspector.ShowAsset = [this](const std::string& id) { ShowAsset(id); };
 	}

```

---

## Step 6: A Large Picture

A tile is as wide as your thumb. That is enough to find something, but not to see the difference between two kinds of brick. So the tooltip gets the same picture again, as large as you like. This is why we keep 512 pixels.

**Update `Editor/src/Core/Previews.h`:**

```diff
 		bool Show = true;
 		glm::vec3 Background{ 0.07f };
 		// Chapter 72c
+		bool ShowLarge = true;     // At the mouse
+		float LargeSize = 20.0f;   // In letters
 		bool Keep = true;          // In a folder, for the next start
 	};

```

**Update `Editor/src/Panels/AssetPanel.h`:**

```diff
 #include <map>
 #include <set>
 #include <string>
+#include <utility>
 #include <vector>

 struct ImGuiMultiSelectIO;
...
 		void DrawArrow(const AssetItem& item, float x, float y);
 		void DrawPicture(const AssetItem& item, const Theme& theme, const ImVec2& corner, const ImVec2& size);
 		void TurnPicture(const AssetItem& item, const ImVec2& corner, const ImVec2& size);
+		void DrawTooltip(const AssetItem& item);  // Chapter 72c
 		void DrawMenu();
 		void ApplyRequests(const ImGuiMultiSelectIO& io);
 		std::vector<std::string> GetSelected(const std::string& first) const;
...
 		std::string m_ScrollTo;
 		bool m_ShowsFolder = true;   // Open the tree down to the folder
 		bool m_CanAdd = true;
+		std::pair<std::string, std::string> m_Facts;  // About the asset in the tooltip, because reading its file takes time (Chapter 72c)
 		std::function<void()> m_Next;  // After the list, because it can change it
 	};
 }
```

**Update `Editor/src/Panels/AssetPanel.cpp`:**

```diff

 #include <imgui.h>
 #include <imgui_internal.h>  // Rectangles
+#include <spdlog/fmt/fmt.h>

 #include <algorithm>
 #include <utility>
...
 		list->AddText(ImGui::GetFont(), iconSize, corner + 0.5f * (size - text), isFaulty ? ImGui::GetColorU32(ImGuiCol_TextDisabled) : GetColor(item.Kind, theme), icon);
 	}

+	// Chapter 72c
+	static std::string DescribeFile(const AssetItem& item)
+	{
+		std::string text;
+		const std::filesystem::path file = VizEngine::Paths::Resolve(GetFile(item.ID));
+		glm::ivec2 size(0);
+		if (item.Kind == AssetKind::Texture && item.IsPart)
+		{
+			if (const auto texture = GetModelTexture(item.ID))
+				size = { texture->GetWidth(), texture->GetHeight() };
+		}
+		else if (item.Kind == AssetKind::Texture || item.Kind == AssetKind::Sky)
+			size = VizEngine::Image::ReadSize(file);
+		if (size.x > 0)
+			text = fmt::format("{} x {} pixels", size.x, size.y);
+
+		std::error_code error;
+		if (const std::uintmax_t bytes = std::filesystem::file_size(file, error); !error && !item.IsPart && item.Kind != AssetKind::Folder)
+			text += (text.empty() ? "" : ", ") + (bytes < 1000000 ? fmt::format("{:.1f} KB", bytes / 1e3) : fmt::format("{:.1f} MB", bytes / 1e6));
+		return text;
+	}
+
+	void AssetPanel::DrawTooltip(const AssetItem& item)
+	{
+		if (!ImGui::BeginItemTooltip()) return;
+		if (Pictures.Options.ShowLarge && Previews::CanShow(item.Kind))
+		{
+			if (const VizEngine::Texture* picture = Pictures.Get(item.ID, ImGui::GetTime()))
+			{
+				const ImVec2 pixels(static_cast<float>(picture->GetWidth()), static_cast<float>(picture->GetHeight()));
+				const float side = Pictures.Options.LargeSize * ImGui::GetFontSize();
+				ImGui::Image(static_cast<ImTextureID>(picture->GetID()), pixels * (side / std::max(pixels.x, pixels.y)), ImVec2(0.0f, 1.0f), ImVec2(1.0f, 0.0f));
+			}
+		}
+		ImGui::TextUnformatted(item.ID.c_str());
+		if (m_Facts.first != item.ID || ImGui::IsWindowAppearing())
+			m_Facts = { item.ID, DescribeFile(item) };
+		if (!m_Facts.second.empty())
+			ImGui::TextDisabled("%s", m_Facts.second.c_str());
+		if (const FilesBehind* files = Pictures.GetFiles(item.ID); files && files->Files.size() > 1)
+			ImGui::TextDisabled("Uses %zu other files", files->Files.size() - 1);
+		ImGui::EndTooltip();
+	}
+
 	// Lies on the tile, so a drag here does not take the file along
 	void AssetPanel::TurnPicture(const AssetItem& item, const ImVec2& corner, const ImVec2& size)
 	{
...
 				ImGui::SetNextItemAllowOverlap();
 				ImGui::Selectable("##Item", m_Selected.contains(item.ID), ImGuiSelectableFlags_SpanAllColumns);
 				UseItem(item);
-				ImGui::SetItemTooltip("%s", item.ID.c_str());
+				DrawTooltip(item);
 				ImGui::SameLine(0.0f, 0.0f);
 				DrawArrow(item, corner.x, corner.y);
 				const float left = corner.x + (item.IsPart ? 2.4f : 1.2f) * letter;
...
 				ImGui::SetNextItemAllowOverlap();
 				ImGui::Selectable("##Item", m_Selected.contains(item.ID), ImGuiSelectableFlags_None, size);
 				UseItem(item);
-				ImGui::SetItemTooltip("%s", item.ID.c_str());
+				DrawTooltip(item);

 				DrawPicture(item, theme, corner, ImVec2(width, picture));
 				TurnPicture(item, corner, ImVec2(width, picture));
...
 			.Field("Pictures", &PreviewOptions::Show).Help("Pictures instead of icons. For models, prefabs and materials, the editor has to load the files once")
 			.Color("Background of the Pictures", &PreviewOptions::Background)
 			// Chapter 72c
+			.Field("Large Picture", &PreviewOptions::ShowLarge).Help("Where the mouse rests")
+			.Field("Size of the Large Picture", &PreviewOptions::LargeSize, { 8.0f, 40.0f }).Help("In letters")
 			.Field("Keep Pictures", &PreviewOptions::Keep).Help("On the disk, so that they are there at once after the next start");
 	}
 }
```

The width and height of an image are in the first bytes of its file, so we do not have to read the rest. We still do it only once for each tooltip, and not in each frame.

The number of other files is a present from Step 2. We needed it for the stamp, and now it also tells you why your small prefab is so heavy.

The list has large pictures too. It has no small ones, so `Get()` asks for the picture when the mouse rests on a line, and it comes a moment later.

---

## Step 7: A Limit for the Folder

Each change makes a new picture, and the old one stays. With 400 KB each, this needs an end.

**Update `Editor/src/Core/PictureFolder.h`:**

```diff

 #include <VizEngine/Core/Image.h>

+#include <cstdint>
 #include <filesystem>
 #include <string>

...
 	 */
 	std::filesystem::path GetPictureFile(const std::filesystem::path& folder, const std::string& id, const std::string& stamp);

-	/** A file that is broken goes away. */
+	/** Also notes that somebody needs it, for ShrinkFolder(). A file that is broken goes away. */
 	VizEngine::Image ReadPicture(const std::filesystem::path& file);

 	void WritePicture(const std::filesystem::path& file, const VizEngine::Image& picture);
+
+	/** Deletes the pictures that nobody has needed for the longest time. @param size In bytes, of all pictures that may stay */
+	void ShrinkFolder(const std::filesystem::path& folder, std::uintmax_t size);
 }
```

**Update `Editor/src/Core/PictureFolder.cpp`:**

```diff

 #include <VizEngine/Core/Paths.h>

-#include <cstdint>
+#include <algorithm>
 #include <cstdio>
 #include <random>
+#include <utility>
+#include <vector>

 namespace fs = std::filesystem;

...
 		std::error_code error;
 		if (picture.IsEmpty())
 			fs::remove(file, error);
+		else
+			fs::last_write_time(file, fs::file_time_type::clock::now(), error);
 		return picture;
 	}

...
 		if (fs::exists(temporary, error))
 			fs::remove(temporary, error);
 	}
+
+	void ShrinkFolder(const fs::path& folder, std::uintmax_t size)
+	{
+		std::error_code error;
+		std::vector<std::pair<fs::file_time_type, fs::path>> files;
+		for (fs::directory_iterator i(folder, error), end; !error && i != end; i.increment(error))
+		{
+			std::error_code gone;  // Another editor can be faster
+			if (const auto time = i->last_write_time(gone); !gone)
+				files.emplace_back(time, i->path());
+		}
+		std::sort(files.rbegin(), files.rend());
+
+		// The newest ones first. From where the size is reached, all others go
+		std::uintmax_t sum = 0;
+		for (const auto& [time, file] : files)
+		{
+			if (const std::uintmax_t bytes = fs::file_size(file, error); !error)
+				sum += bytes;
+			if (sum > size)
+				fs::remove(file, error);
+		}
+	}
 }
```

Which pictures should go? Not the oldest ones. A material that you made a year ago and see every day is old, but useful. We want to know when somebody has *used* a file. Many systems do not write this down, to save time. So `ReadPicture()` does it: it sets the time of the file to now.

**Update `Editor/src/Core/Previews.h`:**

```diff

 		/** Forgets the ones that nobody has seen for the longest time. Never one that is visible, or it would come again at once. */
 		void Shrink(size_t count, double time);
+		void Clear() { m_Entries.clear(); }

 		size_t GetCount() const { return m_Entries.size(); }

...
 		bool ShowLarge = true;     // At the mouse
 		float LargeSize = 20.0f;   // In letters
 		bool Keep = true;          // In a folder, for the next start
+		int Limit = 500;           // Megabytes
 	};

 	class Previews
...
 		// Chapter 72c
 		/** The next frame gives the picture of the scene that is open. @param camera For a square picture */
 		void TakeScene(const std::string& path, const VizEngine::Camera& camera);
+		void DeleteAll();

 		/** Null if nobody has wanted a picture of it, or not yet. */
 		const FilesBehind* GetFiles(const std::string& id) const;
...
 		const std::filesystem::file_time_type m_Start = std::filesystem::file_time_type::clock::now();
 		std::map<std::string, FilesBehind> m_Files;      // Of the assets that somebody sees
 		double m_NextCheck = 0.0;
+		bool m_HasCleaned = false;
 		std::string m_SavedScene;
 		VizEngine::RenderView* m_SceneView = nullptr;    // Only until the picture is there

```

**Update `Editor/src/Core/Previews.cpp`:**

```diff
 		}
 		m_IsQuiet = canLoad && time - m_LastInput >= s_Pause;
 		m_Studio.Background = Options.Background;
+		if (!std::exchange(m_HasCleaned, true) && Options.Keep)
+			m_Writing.push_back(std::async(std::launch::async, ShrinkFolder, m_Folder, 1000000ull * Options.Limit));

 		// First what is done, with the stamps of the last frame
 		if (m_Turned.empty() && !m_Drawn.empty())
...
 		}
 	}

+	void Previews::DeleteAll()
+	{
+		ShrinkFolder(m_Folder, 0);
+		m_List.Clear();
+	}
+
 	void Previews::TakeScene(const std::string& path, const VizEngine::Camera& camera)
 	{
 		if (!Options.Show) return;
```

The limit is checked once, in a thread at the start of the program. Until the next start, the folder can become larger. "Delete All Pictures" is the same function with a limit of 0.

**Update `Editor/src/Panels/AssetPanel.cpp`:**

```diff
 					VizEngine::DrawField(VizEngine::Engine::Get().GetUIManager(), field, field.Get(group.Object));
 				}
 			}
+			// Chapter 72c
+			if (ImGui::Button("Delete All Pictures"))
+				Pictures.DeleteAll();
+			ImGui::SetItemTooltip("Of all projects. The editor makes them again when you look at the files, and those of scenes when you save");
 			ImGui::EndPopup();
 		}
 	}
...
 			// Chapter 72c
 			.Field("Large Picture", &PreviewOptions::ShowLarge).Help("Where the mouse rests")
 			.Field("Size of the Large Picture", &PreviewOptions::LargeSize, { 8.0f, 40.0f }).Help("In letters")
-			.Field("Keep Pictures", &PreviewOptions::Keep).Help("On the disk, so that they are there at once after the next start");
+			.Field("Keep Pictures", &PreviewOptions::Keep).Help("On the disk, so that they are there at once after the next start")
+			.Field("Limit for Kept Pictures", &PreviewOptions::Limit, { 10.0f, 5000.0f }).Help("Megabytes. At the start, the editor deletes what nobody has looked at for the longest time");
 	}
 }
```

**Update `Tests/src/ThumbnailTests.cpp`:**

```diff
 	WritePicture(file, MakeImage(2, 2));
 	WritePicture(file, MakeImage(3, 3));
 	CHECK(std::distance(fs::directory_iterator(Folder / "pictures"), fs::directory_iterator()) == 1);
+	SetAge(file, 60);
 	CHECK(ReadPicture(file).Width == 3);
+	CHECK(fs::last_write_time(file) > fs::file_time_type::clock::now() - std::chrono::minutes(1));

 	Write("pictures/b.png", "no picture");
 	CHECK(ReadPicture(Folder / "pictures/b.png").IsEmpty());
 	CHECK_FALSE(fs::exists(Folder / "pictures/b.png"));
 }
+
+TEST_CASE_FIXTURE(ThumbnailFixture, "What nobody has needed for the longest time goes first")
+{
+	fs::create_directories(Folder / "pictures");
+	for (int i = 1; i <= 4; i++)
+	{
+		const std::string name = "pictures/" + std::to_string(i);
+		Write(name, std::string(100, ' '));
+		SetAge(Folder / name, i == 1 ? 0 : 10 - i);  // 1, 4, 3, 2
+	}
+	const auto count = [&] { return std::distance(fs::directory_iterator(Folder / "pictures"), fs::directory_iterator()); };
+	ShrinkFolder(Folder / "pictures", 400);
+	CHECK(count() == 4);
+	ShrinkFolder(Folder / "pictures", 250);
+	CHECK(count() == 2);
+	CHECK(fs::exists(Folder / "pictures/1"));
+	CHECK(fs::exists(Folder / "pictures/4"));
+	ShrinkFolder(Folder / "pictures", 0);
+	CHECK(count() == 0);
+	ShrinkFolder(Folder / "none", 0);  // Before the first picture
+}
```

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

Open the scene `street.scene` in the editor:

1. **Search for `diff`.** All textures are there after a moment, also while you move the mouse.
2. **Search for `.hdr`.** A sky is twice as wide as it is high:

   ![The tile of a sky in the evening, with a bright sun above the horizon](../images/72c-skies.png)

3. **Close the editor and open it again.** Open the folder `prefabs`. The pictures are there at once, although no prefab was loaded.
4. **Save the scene** with Ctrl+S, and open the folder `scenes`:

   ![The folder scenes. The tile of street.scene shows the street at night, the other one has an icon](../images/72c-scenes.png)

5. **Let the mouse rest** on a tile:

   ![A large picture of a house next to the mouse, with its path, the size of its file and the number of other files](../images/72c-large.png)

6. **Change a texture** in a paint program, and save it. Its own picture changes, and also the one of each material with this texture. Nobody has told the material.
7. **Play the game** with F5, and look at textures that you have not seen yet. They get their pictures. A new model has to wait until you press Stop.
8. **Look at the options** in the menu of the panel, or in the preferences:

   ![The options of the asset browser, with the size of the large picture, a limit for kept pictures and the button Delete All Pictures](../images/72c-options.png)

Where is the folder? Next to the other files of the editor, with the name `Editor.pictures`. On Linux this is `~/.local/share/VizPsyche/Editor`, and on Windows `%APPDATA%\VizPsyche\Editor`.

---

## What Does It Cost?

Measured in Release on Linux, from the moment in which the first picture is missing until all visible tiles have one:

| What is visible | First time | After a new start |
|---|---|---|
| 21 materials | 0.68 s | 0.10 s |
| 11 prefabs | 0.53 s | 0.05 s |
| 8 models | 0.66 s | 0.03 s |
| 24 textures with 1024 pixels | 0.10 s | 0.10 s |

Small textures win nothing. At most four pictures arrive in each frame, and both ways are fast enough for that. The largest image of the example assets needs 65 ms, its kept picture 3 ms.

How many threads? The 24 textures again:

| Threads | 1 | 2 | 4 | 8 |
|---|---|---|---|---|
| Time | 0.40 s | 0.20 s | 0.10 s | 0.07 s |

We stay at four, because the rest of the computer has work to do too.

| What | Cost |
|---|---|
| `Update()` with 22 visible tiles, each frame | 0.02 ms on average |
| Checking the files behind them, once per second in a thread | 0.4 to 2.9 ms |
| Writing a picture, in a thread | 25 ms |
| A kept picture on the disk | about 400 KB, so 500 MB are about 1200 pictures |
| A picture in memory | 1.4 MB. We keep 100, or all that are visible |

---

## Limits of the Method

- **The first time still needs the main thread** for models, prefabs and materials. A large file stops the editor for up to half a second.
- **A model that changes while the editor runs** still shows its old picture until the next start.
- **A picture shows the quality of its moment,** and now also after a new start. "Delete All Pictures" helps.
- **Files inside a `.glb` file** are not followed. It normally contains everything itself. If it names a file outside, we do not notice when that one changes.
- **Transparent textures** can have dark edges, because invisible pixels count in the average too.
- **If you rename a folder,** all pictures of its files are made again. The old ones stay until the limit is reached.
- **Not tried on Windows.** The code compiles with clang-cl and passes the tests, but nobody has looked at the window.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| A material has an old picture after a new start | Only the time of its own file was checked | All files behind it belong to the stamp |
| Some textures are upside down, but not always the same ones | The setting of `stb_image` is global | `stbi_set_flip_vertically_on_load_thread()` |
| The picture of a scene shows another scene | The next scene was opened in the same frame | Wait for one frame with `m_IsNextDue` |
| No picture is ever found again | The name comes from `std::hash`, or from a relative path | FNV-1a, and the whole path |
| The program crashes when it ends | A thread still uses something that is gone | Declare the futures after everything that their threads use |
| The editor hangs on two prefabs that use each other | The search follows the circle | Remember what is already in the list |
| Pictures of skies are white or black | One exposure for all | Measure the brightness in the middle |
| Tiles flicker on a large screen | More pictures are visible than we keep | Never forget a visible one |

---

## Milestone

**Chapter 72c Complete — Thumbnails**

At this point, your engine has:

**Images without OpenGL**, which every thread can read, shrink and write.

**A list of all files behind an asset**, without loading it.

**Pictures that survive the end of the program**, and are never out of date without anybody noticing.

**Pictures of textures, skies and scenes**, and a large one at the mouse.

---

## Exercises

1. **How large is it really?** `AssetFiles` already asks for the size of each file. Add them up in `FilesBehind`, and show the sum in the tooltip: "Uses 20 other files, 14.2 MB together". *Check:* for a material with one texture, the number is the size of the material plus the size of the texture.
2. **A sky as you will see it.** Add an option for the brightness of skies, from 0.1 to 1, instead of the fixed 0.3. Where does it have to go, so that the pictures change? *Check:* move the slider, and all visible skies become brighter within a second. Move it back, and the old pictures come from the folder.
3. **A limit that always holds.** Call `ShrinkFolder()` again after every 100 written pictures. *Check:* set the limit to 10 MB, scroll through all textures, and look at the size of the folder. It never has much more than 50 MB, also without a new start.

---

## What's Next

You can find every file now, and see what is in it. But try to rename one. You have to do it outside of the editor, and then a pink cube stands in every scene that used the old name.

**Chapter 72d: Changing Files** renames, moves and deletes files, and repairs all places that use them. For this, it has to know who uses a file. You already have the other half of the answer.

> **Next:** [Chapter 72d: Changing Files](72d_ChangingFiles.md)

> **Previous:** [Chapter 72b: Previews](72b_Previews.md)

> **Index:** [Table of Contents](INDEX.md)
