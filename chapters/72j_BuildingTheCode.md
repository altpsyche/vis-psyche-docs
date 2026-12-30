\newpage

# Chapter 72j: Building the Code

The editor builds the C++ code of your project now. It does it when you open the project, and each time you save a file. Mistakes are in the console, and a double click opens the file at the right line.

---

## Introduction

The new project of **Chapter 72i** has a ball, five gems, and the code for both. But nothing moves, because nobody has built the code. For that, you had to go to a terminal, type two CMake commands with the path of an installed engine, and start the editor with a paths file.

Somebody who works on a game changes its code many times per hour. Hot reload (**Chapter 66e**) already loads each new build. What is missing is the build.

**This chapter's solution**: the editor starts CMake itself.

That sounds easy. `std::system("cmake --build build")` is one line. It would also stop the editor for eight seconds, write its messages into a terminal that nobody sees, and tell us nothing but "failed". The work of this chapter is everything around that line: read the messages while they come, understand them, and go on with the picture 60 times per second.

The idea to keep from this chapter:

> **The editor does not compile. It starts the tools, reads what they say, and never waits for them.**

---

## What We're Building

![The editor with the project Gems. In the menu bar, behind the buttons for the game, a bar shows the text Building and how far it is](../images/72j-build.png)

| Class / File | Description |
|---|---|
| **Engine**, **Paths** update | A game can come later, and an editor also runs without one. |
| **VizEngine/CMakeLists.txt** update | The build folder of the engine can be used like an installed engine. |
| **Process** | A program that works for us. We read what it writes. |
| **BuildOutput** | Finds mistakes, warnings, places and the progress in the text of the tools. |
| **GameBuild** | Knows when to build, and which commands to use. |
| **ConsolePanel** update | A double click on a line opens the code. |
| **CodeCommands** | Connects the build with the engine, the console and the menu bar. |

---

## Background

### Who should compile?

There are two ways again. An editor can call the compiler itself, with all files and settings. Unreal does this with a build tool of its own. Or it uses the build system that the project already has.

We take the second way. The project stays a normal CMake project. You can build it without the editor, in VS Code, or on a server. The editor only runs the same two commands that you would type:

```text
cmake -S <project> -B <project>/build/editor <settings>
cmake --build <project>/build/editor
```

The build folder is not `build`, but `build/editor`. If you also build by hand, with another compiler or for a debugger, both do not disturb each other.

### Talking to a program

A program has two outputs, one for text and one for errors. Usually, both go to the terminal. We put a **pipe** there: the program writes into one end, and we read from the other one.

A pipe has a trap. It holds a small amount of text, 64 KB on Linux. If nobody reads, the program waits at its next line, and it waits forever. So we read in each frame. If nothing is there, we go on at once.

A line can come in two parts, because the program was still writing it. So the last part without an end of line waits for the next frame.

```mermaid
flowchart LR
    A[A file was saved] --> B[cmake]
    B -- lines --> C[GameBuild]
    C -- mistakes --> D[Console]
    C -- progress --> E[Menu bar]
    B -- new library --> F[Engine loads the game]
```

### Which engine does the game get?

`find_package(VizPsyche)` in the project looks for the file `VizPsycheConfig.cmake`. The installed engine has it (**Chapter 68**). But your editor runs from the build folder of the engine. There are three ways out:

1. You install the engine after each change. You would forget it.
2. The game contains the engine as source code, as the Sandbox does. Then every project would build the whole engine again.
3. The build folder gets a `VizPsycheConfig.cmake` too, which points at the files where they are now.

CMake can do the third one with one command: `export()`. It writes the same file as `install(EXPORT)`, but with the paths of the source folder and the build folder.

---

## Step 1: A Game That Comes Later

Up to now, the engine loads the game at its start, and ends if that fails. For a player, this is right. An editor has to go on. If the code of a project has a mistake, the editor is the place to correct it.

**Update `VizEngine/src/VizEngine/Core/Paths.h`:**

```diff

 		/** The library with the code of the game. Empty if the program contains its game itself (Chapter 66d). */
 		static const std::filesystem::path& GetGameLibrary() { return s_GameLibrary; }
+		/** See Engine::LoadGame() (Chapter 72j). */
+		static void SetGameLibrary(const std::filesystem::path& file) { s_GameLibrary = file; }
+		/** The library in a paths file, without opening it. Empty if the file is for another project (Chapter 72j). */
+		static std::filesystem::path ReadGameLibrary(const std::filesystem::path& pathsFile, const std::filesystem::path& projectFile);

 		/**
 		 * Text for the log and for libraries. On Windows, path.string() loses some characters.
```

**Update `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```diff
 		return IsFolderName(name) ? name : "";
 	}

+	fs::path Paths::ReadGameLibrary(const fs::path& pathsFile, const fs::path& projectFile)
+	{
+		json paths;
+		if (!ReadObject(pathsFile, paths).empty())
+			return {};
+		const std::string project = ReadText(paths, "project"), library = ReadText(paths, "library");
+		std::error_code error;
+		if (library.empty() || !fs::equivalent(pathsFile.parent_path() / FromUtf8(project), projectFile, error))
+			return {};
+		return pathsFile.parent_path() / FromUtf8(library);
+	}

 	bool Paths::HasRoot(const std::string& path)
 	{
```

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff

 		// False for a program that shows the scene only in views of its own, such as an editor (Chapter 67b)
 		bool SceneInWindow = true;
+
+		// False for a program that goes on without the game if its library cannot be loaded (Chapter 72j)
+		bool NeedsGame = true;
 	};

 	/**
...
 		void ReloadGame() { m_WantsReload = true; }

 		/**
+		 * Before the next frame, replace the game with another library, with the scene of Application::KeepScene() (Chapter 72j).
+		 * From then on, its new builds come by themselves (Chapter 66e). In OnCreate(), it is the first game.
+		 */
+		void LoadGame(const std::filesystem::path& library);
+
+		/**
 		 * Draws the active scene into the window, through its active camera (Chapter 65b).
 		 * The first call creates it, from OnCreate() on. An application only needs it to change settings.
 		 * If the game is loaded again, it starts with the default ones, before OnSceneLoaded() (Chapter 66e).
...
 		double m_IdleWait = 0.0;  // Seconds (Chapter 67c)
 		bool m_HasNewEvent = false;  // Ends the wait
 		bool m_WantsReload = false;  // Chapter 71f
+		bool m_WantsGame = false;    // Chapter 72j
 		bool m_Running = false;
 		bool m_SceneInWindow = true;  // Chapter 67b
 		bool m_HasDebugContext = false;
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 			// Before the first scene, which needs the components of the game (Chapter 66d)
 			const std::filesystem::path copies = config.HotReload ? Paths::GetUserFile(".game") : std::filesystem::path();  // Chapter 66e
 			if (!Paths::GetGameLibrary().empty() && !m_Game.Load(Paths::GetGameLibrary(), copies))
-				m_Running = success = false;  // The log says why
+				m_Running = success = !config.NeedsGame;  // The log says why
+			m_WantsGame = false;  // Chapter 72j

 			// The window can have another size than the application asked for, because of the settings
 			// file or a scaled display. So tell the real size once (Chapter 55b)
...
 				bool isReloaded = std::exchange(m_WantsReload, false);  // Chapter 71f
 				if (isReloaded)
 					m_Game.LoadAgain(keep);
+				if (m_WantsGame && app->CanReloadGame())  // Chapter 72j
+				{
+					m_WantsGame = false;
+					keep();
+					m_Game.Load(Paths::GetGameLibrary(), copies);  // If it fails, the log says why
+					isReloaded = true;
+				}
 				if (config.HotReload && currentTime >= nextFileCheck)
 				{
 					nextFileCheck = currentTime + 0.25;
...
 		return false;
 	}

+	void Engine::LoadGame(const std::filesystem::path& library)
+	{
+		Paths::SetGameLibrary(library);
+		m_WantsGame = true;
+	}
+
 	SceneRenderer& Engine::GetSceneRenderer()
 	{
 		VP_CORE_ASSERT(m_Window, "Engine not initialized or already shut down!");
```

- **`LoadGame()` only makes a note.** It is called from the user interface, in the middle of a frame. At that moment, code of the old game may still be running. The engine replaces it between two frames, where it also reloads a new build (**Chapter 66e**).
- **`CanReloadGame()`** is false while the application does something that a reload would break (**Chapter 71f**). Then the note stays, and the next frame asks again.
- **In `OnCreate()`**, no scene is loaded yet. The engine loads the game after that anyway, so the note is not needed.
- **`ReadGameLibrary()`** also checks the project. A build folder can contain the paths file of an example or a tool, and that library would be the wrong game.

---

## Step 2: The Build Folder as a Package

**Update `VizEngine/CMakeLists.txt`:**

```diff
     VERSION ${VizPsyche_VERSION}
     COMPATIBILITY SameMinorVersion
 )
+
+# The same for the build folder, so that the editor can build games without an installed engine (Chapter 72j).
+# These files name the places in the source tree and in the build folder
+set(BUILD_PACKAGE_FOLDER ${CMAKE_BINARY_DIR}/${PACKAGE_FOLDER})
+set(RESOURCES_FOLDER ${CMAKE_CURRENT_SOURCE_DIR}/src/resources)
+configure_package_config_file(cmake/VizPsycheConfig.cmake.in ${BUILD_PACKAGE_FOLDER}/VizPsycheConfig.cmake
+    INSTALL_DESTINATION ${BUILD_PACKAGE_FOLDER}
+    PATH_VARS RESOURCES_FOLDER
+    INSTALL_PREFIX ${CMAKE_BINARY_DIR}
+)
+configure_file(${CMAKE_CURRENT_BINARY_DIR}/VizPsycheConfigVersion.cmake ${BUILD_PACKAGE_FOLDER}/VizPsycheConfigVersion.cmake COPYONLY)
+configure_file(cmake/VizPsycheGame.cmake ${BUILD_PACKAGE_FOLDER}/VizPsycheGame.cmake COPYONLY)
+export(EXPORT VizPsycheTargets NAMESPACE VizPsyche:: FILE ${BUILD_PACKAGE_FOLDER}/VizPsycheTargets.cmake)
+
 install(
     FILES
         ${CMAKE_CURRENT_BINARY_DIR}/VizPsycheConfig.cmake
```

The file `VizPsycheConfig.cmake.in` is the same one as before. Only the folders are different, and `INSTALL_PREFIX` says what they are relative to.

**Update `VizEngine/cmake/VizPsycheConfig.cmake.in`:**

```diff

 include("${CMAKE_CURRENT_LIST_DIR}/VizPsycheTargets.cmake")

+# A build folder of Visual Studio has several engines. The editor says which one it runs with (Chapter 72j)
+if(VIZPSYCHE_ENGINE_TYPE)
+    string(TOUPPER "${VIZPSYCHE_ENGINE_TYPE}" engine_type)
+    set_target_properties(VizPsyche::VizEngine VizPsyche::Player PROPERTIES IMPORTED_CONFIGURATIONS "${engine_type}")
+endif()
+
 # Visual Studio has two standard libraries, and game and engine need the same one. So a Debug game takes the one of
 # the engine. It still has no optimization and all assertions, but fits into a Release engine, as on Linux
 if(MSVC)
```

With Visual Studio, one build folder can have a Debug engine and a Release engine. The game must link the one that the editor runs with. Otherwise, there would be two engines in one process, and the game would register its components in the wrong one. An installed engine has only one type, so nobody sets this variable there.

---

## Step 3: A Program That Works for Us

`StartProgram()` from **Chapter 72i** starts a program that we forget at once. This one we keep.

**Update `Editor/src/Core/Programs.h`:**

```diff

 #pragma once

+#include <filesystem>
+#include <map>
 #include <string>
 #include <vector>

...
 	 * @return False if there is no such program
 	 */
 	bool StartProgram(const std::vector<std::string>& command);
+
+	/** Is there a program with this name in the folders of PATH? (Chapter 72j) */
+	bool FindProgram(const std::string& name);
+
+	/** "code --goto {file}:{line}" in parts. Text in quotes stays together. */
+	std::vector<std::string> SplitCommand(const std::string& command);
+
+	/**
+	 * @param command With {file} and {line}. Empty: the first code editor that we find, or false
+	 * @param line 0: the path is a folder
+	 */
+	bool OpenCode(const std::string& command, const std::string& path, int line);
+
+	/** A program that works for us. We read what it writes, and never wait for it (Chapter 72j). */
+	class Process
+	{
+	public:
+		Process() = default;
+		~Process() { Stop(); }
+		Process(const Process&) = delete;
+		Process& operator=(const Process&) = delete;
+
+		/** @param variables Of the environment, in addition to ours. @return False if there is no such program */
+		bool Start(const std::vector<std::string>& command, const std::map<std::string, std::string>& variables = {});
+
+		/** What it has written since the last call, normal output and errors in one text. Notices the end too. */
+		std::string Read();
+
+		bool IsRunning() const { return m_IsRunning; }
+		int GetExitCode() const { return m_ExitCode; }  // After the end. 0: all went well
+
+		/** With all programs that it has started itself. */
+		void Stop();
+
+	private:
+		std::string ReadPipe();
+		void Close();
+
+		bool m_IsRunning = false;
+		int m_ExitCode = 0;
+#ifdef _WIN32
+		void* m_Process = nullptr;
+		void* m_Job = nullptr;
+		void* m_Pipe = nullptr;
+#else
+		int m_Process = 0;
+		int m_Pipe = -1;
+#endif
+	};
 }
```

**Update `Editor/src/Core/Programs.cpp`:**

```diff

 #include "Programs.h"

-#include <filesystem>
+#include <algorithm>
+#include <chrono>
+#include <cstdlib>
+#include <thread>
+#include <utility>

 #ifdef _WIN32
 	#include <windows.h>
 #else
+	#include <csignal>
 	#include <fcntl.h>
 	#include <sys/wait.h>
 	#include <unistd.h>
 #endif

+namespace fs = std::filesystem;
+
 namespace Editor
 {
 #ifdef _WIN32
+	static fs::path ToPath(const std::string& text) { return fs::path(std::u8string(text.begin(), text.end())); }
+
 	// Windows gives a program one text, and each program divides it itself. These are the rules that almost all of them use:
 	// quotes around an argument, and before a quote, each \ and the quote itself get another \ in front
 	static std::wstring JoinCommand(const std::vector<std::string>& command)
...
 			if (!line.empty()) line += L' ';
 			line += L'"';
 			size_t slashes = 0;
-			for (const wchar_t c : std::filesystem::path(std::u8string(argument.begin(), argument.end())).wstring())
+			for (const wchar_t c : ToPath(argument).wstring())
 			{
 				if (c == L'"') line.append(slashes + 1, L'\\');
 				slashes = c == L'\\' ? slashes + 1 : 0;
...
 		CloseHandle(process.hProcess);
 		return true;
 	}
+
+	// ----- Process (Chapter 72j) -----
+
+	bool Process::Start(const std::vector<std::string>& command, const std::map<std::string, std::string>& variables)
+	{
+		Stop();
+		// Our own environment, which the other program gets as a copy
+		for (const auto& [name, value] : variables) SetEnvironmentVariableW(ToPath(name).c_str(), ToPath(value).c_str());
+
+		SECURITY_ATTRIBUTES inherit = { sizeof(inherit), nullptr, TRUE };
+		HANDLE ours = nullptr, theirs = nullptr;
+		if (!CreatePipe(&ours, &theirs, &inherit, 0)) return false;
+		SetHandleInformation(ours, HANDLE_FLAG_INHERIT, 0);
+		const HANDLE nothing = CreateFileW(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, &inherit, OPEN_EXISTING, 0, nullptr);
+		STARTUPINFOW start = { sizeof(start) };
+		start.dwFlags = STARTF_USESTDHANDLES;
+		start.hStdInput = nothing;
+		start.hStdOutput = start.hStdError = theirs;
+
+		// Everything that it starts belongs to the job too. When the job is closed, all of them end
+		m_Job = CreateJobObjectW(nullptr, nullptr);
+		JOBOBJECT_EXTENDED_LIMIT_INFORMATION limit = {};
+		limit.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
+		SetInformationJobObject(m_Job, JobObjectExtendedLimitInformation, &limit, sizeof(limit));
+
+		std::wstring line = JoinCommand(command);
+		PROCESS_INFORMATION process = {};
+		m_IsRunning = CreateProcessW(nullptr, line.data(), nullptr, nullptr, TRUE, CREATE_NO_WINDOW | CREATE_SUSPENDED, nullptr, nullptr, &start, &process);
+		CloseHandle(theirs);
+		CloseHandle(nothing);
+		m_Pipe = ours;
+		if (!m_IsRunning)
+		{
+			Close();
+			return false;
+		}
+		AssignProcessToJobObject(m_Job, process.hProcess);
+		ResumeThread(process.hThread);
+		CloseHandle(process.hThread);
+		m_Process = process.hProcess;
+		return true;
+	}
+
+	std::string Process::ReadPipe()
+	{
+		std::string text;
+		char part[4096];
+		DWORD count = 0;
+		while (PeekNamedPipe(m_Pipe, nullptr, 0, nullptr, &count, nullptr) && count > 0 && ReadFile(m_Pipe, part, sizeof(part), &count, nullptr))
+			text.append(part, count);
+		return text;
+	}
+
+	std::string Process::Read()
+	{
+		if (!m_IsRunning) return "";
+		const bool hasEnded = WaitForSingleObject(m_Process, 0) == WAIT_OBJECT_0;
+		const std::string text = ReadPipe();  // Afterwards, so that nothing from before the end is lost
+		if (!hasEnded) return text;
+		DWORD code = 1;
+		GetExitCodeProcess(m_Process, &code);
+		m_ExitCode = static_cast<int>(code);
+		Close();
+		return text;
+	}
+
+	void Process::Stop()
+	{
+		if (!m_IsRunning) return;
+		m_ExitCode = 1;
+		Close();
+	}
+
+	void Process::Close()
+	{
+		for (void** handle : { &m_Job, &m_Process, &m_Pipe })
+			if (void* const old = std::exchange(*handle, nullptr)) CloseHandle(old);
+		m_IsRunning = false;
+	}
 #else
 	// Before fork(), because a child must not ask for memory if another thread was asking at that moment
 	static std::vector<char*> GetArguments(const std::vector<std::string>& command)
...
 		close(ends[0]);
 		return !hasFailed;
 	}
+
+	// ----- Process (Chapter 72j) -----
+
+	bool Process::Start(const std::vector<std::string>& command, const std::map<std::string, std::string>& variables)
+	{
+		Stop();
+		// The first entry with a name counts
+		std::vector<std::string> own;
+		for (const auto& [name, value] : variables) own.push_back(name + "=" + value);
+		std::vector<char*> environment = GetArguments(own);
+		environment.pop_back();
+		for (char** entry = environ; *entry; entry++) environment.push_back(*entry);
+		environment.push_back(nullptr);
+
+		int output[2], failure[2];
+		if (pipe2(output, O_CLOEXEC) != 0) return false;
+		if (pipe2(failure, O_CLOEXEC) != 0)
+		{
+			close(output[0]);
+			close(output[1]);
+			return false;
+		}
+		const std::vector<char*> arguments = GetArguments(command);
+		m_Process = fork();
+		if (m_Process == 0)
+		{
+			setpgid(0, 0);  // What it starts belongs to this group too, so that Stop() reaches all of them
+			const int nothing = open("/dev/null", O_RDONLY);
+			dup2(nothing, STDIN_FILENO);
+			dup2(output[1], STDOUT_FILENO);
+			dup2(output[1], STDERR_FILENO);
+			execvpe(arguments[0], arguments.data(), environment.data());
+			const char failed = 'x';
+			if (write(failure[1], &failed, 1) < 0) _exit(2);
+			_exit(1);
+		}
+		close(output[1]);
+		close(failure[1]);
+		m_Pipe = output[0];
+		fcntl(m_Pipe, F_SETFL, O_NONBLOCK);  // Read() takes what is there, and does not wait for more
+		char letter = 0;
+		m_IsRunning = m_Process > 0 && read(failure[0], &letter, 1) == 0;
+		close(failure[0]);
+		if (!m_IsRunning)
+		{
+			if (m_Process > 0) waitpid(m_Process, nullptr, 0);
+			Close();
+		}
+		return m_IsRunning;
+	}
+
+	std::string Process::ReadPipe()
+	{
+		std::string text;
+		char part[4096];
+		for (ssize_t count = 0; (count = read(m_Pipe, part, sizeof(part))) > 0;) text.append(part, static_cast<size_t>(count));
+		return text;
+	}
+
+	std::string Process::Read()
+	{
+		if (!m_IsRunning) return "";
+		int state = 0;
+		const bool hasEnded = waitpid(m_Process, &state, WNOHANG) != 0;
+		const std::string text = ReadPipe();  // Afterwards, so that nothing from before the end is lost
+		if (!hasEnded) return text;
+		m_ExitCode = WIFEXITED(state) ? WEXITSTATUS(state) : 1;
+		Close();
+		return text;
+	}
+
+	void Process::Stop()
+	{
+		if (!m_IsRunning) return;
+		// Ninja ends its compilers itself if somebody asks it to end. If that takes too long, nobody is asked any more
+		kill(-m_Process, SIGTERM);
+		bool hasEnded = false;
+		for (int i = 0; i < 100 && !hasEnded; i++)
+		{
+			hasEnded = waitpid(m_Process, nullptr, WNOHANG) != 0;
+			if (!hasEnded) std::this_thread::sleep_for(std::chrono::milliseconds(10));
+		}
+		kill(-m_Process, SIGKILL);
+		if (!hasEnded) waitpid(m_Process, nullptr, 0);
+		m_ExitCode = 1;
+		Close();
+	}
+
+	void Process::Close()
+	{
+		if (m_Pipe >= 0) close(m_Pipe);
+		m_Pipe = -1;
+		m_Process = 0;
+		m_IsRunning = false;
+	}
 #endif
+
+	// ----- Code editors (Chapter 72j) -----
+
+	bool FindProgram(const std::string& name)
+	{
+#ifdef _WIN32
+		wchar_t file[MAX_PATH];
+		for (const wchar_t* ending : { L".exe", L".cmd" })
+			if (SearchPathW(nullptr, ToPath(name).c_str(), ending, MAX_PATH, file, nullptr) > 0) return true;
+		return false;
+#else
+		const char* variable = std::getenv("PATH");
+		const std::string folders = variable ? variable : "";
+		for (size_t begin = 0; begin < folders.size();)
+		{
+			const size_t end = std::min(folders.find(':', begin), folders.size());
+			if (access((folders.substr(begin, end - begin) + "/" + name).c_str(), X_OK) == 0) return true;
+			begin = end + 1;
+		}
+		return false;
+#endif
+	}
+
+	std::vector<std::string> SplitCommand(const std::string& command)
+	{
+		std::vector<std::string> parts;
+		std::string part;
+		bool isQuoted = false, hasPart = false;
+		for (const char c : command)
+		{
+			if (c == '"')
+			{
+				isQuoted = !isQuoted;
+				hasPart = true;
+			}
+			else if (c == ' ' && !isQuoted)
+			{
+				if (hasPart) parts.push_back(std::exchange(part, ""));
+				hasPart = false;
+			}
+			else
+			{
+				part += c;
+				hasPart = true;
+			}
+		}
+		if (hasPart) parts.push_back(part);
+		return parts;
+	}
+
+	bool OpenCode(const std::string& command, const std::string& path, int line)
+	{
+		std::vector<std::string> parts = SplitCommand(command);
+		if (parts.empty())
+		{
+			static const std::vector<std::vector<std::string>> s_Editors = {
+				{ "code", "--goto", "{file}:{line}" },
+				{ "codium", "--goto", "{file}:{line}" },
+				{ "clion", "--line", "{line}", "{file}" },
+				{ "kate", "--line", "{line}", "{file}" },
+				{ "subl", "{file}:{line}" },
+			};
+			for (const std::vector<std::string>& editor : s_Editors)
+				if (parts.empty() && FindProgram(editor.front())) parts = editor;
+			if (parts.empty()) return false;
+		}
+#ifdef _WIN32
+		if (parts[0] == "code" || parts[0] == "codium") parts[0] += ".cmd";
+#endif
+		if (line == 0) return StartProgram({ parts[0], path });
+		for (std::string& part : parts)
+		{
+			if (const size_t place = part.find("{file}"); place != std::string::npos) part.replace(place, 6, path);
+			if (const size_t place = part.find("{line}"); place != std::string::npos) part.replace(place, 6, std::to_string(line));
+		}
+		return StartProgram(parts);
+	}
 }
```

- **Both outputs go into one pipe.** With two pipes, we could not say which line came first, and a mistake would not be below the file that it belongs to.
- **The input is empty.** If a tool asks something, it gets no answer and goes on, or ends. Nobody could type one.
- **First ask for the end, then read.** The other order has a hole: the program writes its last line and ends just after we have read. That line would be lost.
- **`Stop()` ends a family.** CMake starts Ninja or Make, and that starts the compilers. If only CMake ended, 16 compilers would go on. On Linux, all of them are in one process group, and a signal to the negative number reaches the whole group. On Windows, they are in a job, and the system ends them when the job is closed.
- **`SIGTERM` is a question**, and the tools use it to delete half-written files. Who has not answered after a second is ended with `SIGKILL`.
- **`GetArguments()` comes before `fork()`.** After it, the child has a copy of our memory, but only one of our threads. If another thread was in `malloc()` at that moment, its lock stays closed forever in the child.

`OpenCode()` is for the double click. There is no command that every code editor knows, so we try the known ones, and the user can write another one into the preferences.

---

## Step 4: Understanding the Tools

**Create `Editor/src/Core/BuildOutput.h`:**

```cpp
// Editor/src/Core/BuildOutput.h
// Chapter 72j: Building the Code — understands what CMake, Ninja, Make and the compilers write.

#pragma once

#include <optional>
#include <string>

namespace Editor
{
	enum class BuildLevel { Note, Warning, Error };

	/** The messages have to be in English. */
	BuildLevel GetBuildLevel(const std::string& line);

	/** From 0 to 1, for a line that begins with "[ 50%]" or "[3/6]". */
	std::optional<float> GetBuildProgress(const std::string& line);

	struct CodePlace
	{
		std::string File;  // As it is in the line
		int Line = 1;
	};

	/** GCC and Clang: "a.cpp:12:5: error: ...". Visual Studio: "a.cpp(12,5): error ...". CMake: "CMake Error at a.txt:3 (...)". */
	std::optional<CodePlace> FindCodePlace(const std::string& line);
}
```

**Create `Editor/src/Core/BuildOutput.cpp`:**

```cpp
// Editor/src/Core/BuildOutput.cpp

#include "BuildOutput.h"

#include <algorithm>
#include <cstdlib>
#include <regex>

namespace Editor
{
	BuildLevel GetBuildLevel(const std::string& line)
	{
		const auto has = [&](const char* text) { return line.find(text) != std::string::npos; };
		if (has(": error") || has(": fatal error") || has("undefined reference to") || line.starts_with("CMake Error")) return BuildLevel::Error;
		if (has(": warning") || line.starts_with("CMake Warning")) return BuildLevel::Warning;
		return BuildLevel::Note;
	}

	std::optional<float> GetBuildProgress(const std::string& line)
	{
		if (!line.starts_with('[')) return {};
		char* end = nullptr;
		const float done = std::strtof(line.c_str() + 1, &end);  // Also skips the spaces before the number
		if (*end == '%') return std::min(done / 100.0f, 1.0f);
		const float all = *end == '/' ? std::strtof(end + 1, &end) : 0.0f;
		if (all <= 0.0f || *end != ']') return {};
		return std::min(done / all, 1.0f);
	}

	std::optional<CodePlace> FindCodePlace(const std::string& line)
	{
		// The name of the file ends with letters, or the time "12:30:05" would be a place too
		static const std::regex s_Places[] = {
			std::regex(R"(^CMake \w+ at (.+?):(\d+) )"),
			std::regex(R"(^\s*(?:In file included from |from )?((?:[A-Za-z]:)?[^:(]+\.[A-Za-z]\w*):(\d+))"),
			std::regex(R"(^\s*((?:[A-Za-z]:)?[^:(]+\.[A-Za-z]\w*)\((\d+)(?:,\d+)?\))"),
		};
		std::smatch found;
		for (const std::regex& place : s_Places)
			if (std::regex_search(line, found, place)) return CodePlace{ found[1], std::atoi(found[2].str().c_str()) };
		return {};
	}
}
```

These rules look simple, and they are. The compilers have written the same kind of lines for decades, because every code editor reads them:

| Tool | Line |
|---|---|
| GCC, Clang | `src/Game.cpp:12:5: error: expected ';'` |
| Visual Studio | `C:\Game\src\Game.cpp(12,5): error C2143: ...` |
| CMake | `CMake Error at CMakeLists.txt:3 (find_package):` |
| Make | `[ 50%] Building CXX object ...` |
| Ninja | `[3/6] Building CXX object ...` |

A colon can be part of a path on Windows, and a time such as `12:30:05` looks like a place. That is why the second rule allows one letter with a colon at the beginning, and wants an ending with a letter.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/AssetUsers.h
     src/Core/BrowserPlaces.cpp
     src/Core/BrowserPlaces.h
+    src/Core/BuildOutput.cpp
+    src/Core/BuildOutput.h
     src/Core/Calculation.cpp
     src/Core/Calculation.h
     src/Core/ComponentEditing.cpp
```

---

## Step 5: The Build

**Create `Editor/src/Core/GameBuild.h`:**

```cpp
// Editor/src/Core/GameBuild.h
// Chapter 72j: Building the Code — runs CMake and the compiler for the open project, while the editor goes on.

#pragma once

#include "BuildOutput.h"
#include "Programs.h"

#include <VizEngine/Core/FieldFile.h>

#include <cstdint>
#include <filesystem>
#include <functional>
#include <future>
#include <set>
#include <string>
#include <vector>

namespace Editor
{
	struct BuildOptions
	{
		bool AtOpening = true;
		bool WhenSaved = true;  // Another program has written a source file
		int Type = 2;
		std::string Compiler;   // Empty: see GetUsualCompiler()
		std::string Arguments;  // More of them, for CMake
		bool ShowConsole = true;  // After a mistake
		std::string CodeEditor;   // See OpenCode()
	};

	enum class BuildState { None, Working, Done, Failed };

	/** The folder that find_package(VizPsyche) needs: the one of the installed engine, or the build folder. Empty without one. */
	std::filesystem::path FindPackage(const std::filesystem::path& program);

	/** The engine refuses the games of other kinds of compilers (Chapter 68). Empty: the one that CMake takes. */
	std::string GetUsualCompiler();

	/** Does its CMakeLists.txt make a game from the package of the engine? @param folder The one of the project file */
	bool HasGameCode(const std::filesystem::path& folder);

	/** A number that is different after somebody has saved, added or deleted a source file. Can run in any thread. */
	uint64_t GetCodeStamp(const std::filesystem::path& folder);

	class GameBuild
	{
	public:
		BuildOptions Options;

		std::function<void()> OnStart;
		std::function<void(BuildLevel level, const std::string& line)> OnLine;
		std::function<void()> OnEnd;

		/** @param projectFile Of the open project. @param package See FindPackage() */
		GameBuild(const std::filesystem::path& projectFile, std::filesystem::path package);

		/** Is there something to build? */
		bool IsPossible() const { return m_IsPossible; }

		/** Only what has changed. If it is working already, another build follows. */
		void Start();
		/** Everything, from an empty folder. */
		void StartAgain();
		void Stop();

		/** In each frame. @param now Seconds, of a clock that never stops */
		void Update(double now);

		BuildState GetState() const { return m_State; }
		bool IsWorking() const { return m_State == BuildState::Working; }
		float GetProgress() const { return m_Progress; }
		size_t CountMistakes() const { return m_Mistakes.size(); }
		size_t CountWarnings() const { return m_Warnings.size(); }

		/** The library that the build has made. Empty if there is none, or if it is not complete. */
		std::filesystem::path FindLibrary() const;

		/** The compiler can name a file from its own folder. @return The complete path, or an empty one */
		std::filesystem::path FindFile(const std::string& name) const;

		void DescribeOptions(VizEngine::FieldFile& file);

	private:
		std::string GetType() const;
		std::vector<std::string> GetArguments() const;  // For CMake
		void Run(const std::vector<std::string>& command);
		void TakeOutput();
		void TakeLine(std::string line);
		void GoOn();
		void End(BuildState state);
		void LookForChanges(double now);

		std::filesystem::path m_ProjectFile;
		std::filesystem::path m_Project;  // Its folder
		std::filesystem::path m_Folder;   // For the build
		std::filesystem::path m_Package;
		bool m_IsPossible = false;

		BuildState m_State = BuildState::None;
		bool m_IsConfiguring = false;  // CMake writes the build files. The compiler comes next
		float m_Progress = 0.0f;
		bool m_WantsAnother = false;   // After this one
		std::string m_Rest;            // The beginning of a line that is not complete yet
		std::set<std::string> m_Mistakes;  // Visual Studio writes each of them twice
		std::set<std::string> m_Warnings;

		// Source files
		uint64_t m_Built = 0;  // The stamp when the last build has begun, or in the first look
		uint64_t m_Seen = 0;   // In the last look
		double m_NextLook = 0.0;

		Process m_Process;
		std::future<uint64_t> m_Look;  // Its destructor waits for the thread, so it comes last
	};
}
```

**Create `Editor/src/Core/GameBuild.cpp`:**

```cpp
// Editor/src/Core/GameBuild.cpp

#include "GameBuild.h"

#include <VizEngine/Core/GameLibrary.h>
#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <chrono>
#include <fstream>
#include <iterator>
#include <thread>
#include <utility>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	static constexpr const char* s_Types[] = { "Debug", "Release", "RelWithDebInfo" };
	static constexpr const char* s_Notes = "editor-arguments.txt";  // What CMake was called with

	static std::string ReadText(const fs::path& file)
	{
		std::ifstream stream(file, std::ios::binary);
		return stream ? std::string(std::istreambuf_iterator<char>(stream), {}) : "";
	}

	fs::path FindPackage(const fs::path& program)
	{
		// <package>/bin/Editor, or <build folder>/bin/Debug/Editor.exe with Visual Studio
		std::error_code error;
		fs::path folder = program.parent_path();
		for (int i = 0; i < 3; i++, folder = folder.parent_path())
			if (fs::exists(folder / "lib/cmake/VizPsyche/VizPsycheConfig.cmake", error)) return folder;
		return {};
	}

	std::string GetUsualCompiler()
	{
		const std::string kind = VP_COMPILER;
		if (kind == "GCC") return "g++";
		if (kind == "Clang") return "clang++";
		return "";  // On Windows, CMake asks Visual Studio
	}

	bool HasGameCode(const fs::path& folder)
	{
		const std::string text = ReadText(folder / "CMakeLists.txt");
		return text.find("vizpsyche_add_game(") != std::string::npos && text.find("find_package(VizPsyche") != std::string::npos;
	}

	uint64_t GetCodeStamp(const fs::path& folder)
	{
		static const std::set<std::string> endings = { ".cpp", ".cc", ".cxx", ".c", ".h", ".hpp", ".inl", ".cmake", ".txt" };
		uint64_t stamp = 1;
		std::error_code error, unknown;
		fs::recursive_directory_iterator i(folder, fs::directory_options::skip_permission_denied, error);
		for (const fs::recursive_directory_iterator end; !error && i != end; i.increment(error))
		{
			if (i->is_directory(unknown))
			{
				// The assets can be many, and a build folder changes with each build
				const std::string name = Paths::ToUtf8(i->path().filename());
				if (name.starts_with('.') || name == "assets" || name == "build" || fs::exists(i->path() / "CMakeCache.txt", unknown)) i.disable_recursion_pending();
				continue;
			}
			if (!endings.contains(Paths::ToUtf8(i->path().extension()))) continue;
			// The order of the files does not matter, so the numbers are added
			const std::string file = Paths::ToUtf8(i->path()) + "|" + std::to_string(i->last_write_time(unknown).time_since_epoch().count());
			stamp += std::hash<std::string>()(file);
		}
		return stamp;
	}

	GameBuild::GameBuild(const fs::path& projectFile, fs::path package)
		: m_ProjectFile(projectFile), m_Project(projectFile.parent_path()), m_Folder(m_Project / "build/editor"), m_Package(std::move(package))
	{
		m_IsPossible = !m_Package.empty() && HasGameCode(m_Project);
	}

```

- **`FindPackage()`** begins at the program. Next to an installed editor is an installed engine, and next to one from a build folder is its package from Step 2.
- **`GetUsualCompiler()`**: the engine refuses a game from another kind of compiler (**Chapter 68**). The kind of the editor always fits.
- **`HasGameCode()`** only looks for two words. A project without them is not built. The Sandbox is such a project. It is a part of the engine's own build.
- **`GetCodeStamp()`** makes one number from the names and times of all source files. We do not need to know which file is new. The build system finds that out much better. We only want to know whether to ask it.

**Continue `Editor/src/Core/GameBuild.cpp`:**

```cpp
	// ----- The commands -----

	std::string GameBuild::GetType() const { return s_Types[std::clamp(Options.Type, 0, 2)]; }

	std::vector<std::string> GameBuild::GetArguments() const
	{
		std::vector<std::string> arguments = { "-S", Paths::ToUtf8(m_Project), "-B", Paths::ToUtf8(m_Folder),
			"-DCMAKE_PREFIX_PATH=" + Paths::ToUtf8(m_Package.generic_u8string()), "-DCMAKE_BUILD_TYPE=" + GetType(), "-DVIZPSYCHE_ENGINE_TYPE=" EDITOR_BUILD_TYPE };
		if (const std::string compiler = Options.Compiler.empty() ? GetUsualCompiler() : Options.Compiler; !compiler.empty())
			arguments.push_back("-DCMAKE_CXX_COMPILER=" + compiler);
		for (std::string& more : SplitCommand(Options.Arguments)) arguments.push_back(std::move(more));
		return arguments;
	}

	void GameBuild::Start()
	{
		if (!m_IsPossible) return;
		if (IsWorking())
		{
			m_WantsAnother = true;
			return;
		}
		m_State = BuildState::Working;
		m_WantsAnother = false;
		if (OnStart) OnStart();
		m_Progress = 0.0f;
		m_Mistakes.clear();
		m_Warnings.clear();
		m_Built = m_Seen = GetCodeStamp(m_Project);

		std::string notes;
		std::vector<std::string> command = { "cmake" };
		for (const std::string& argument : GetArguments())
		{
			notes += argument + "\n";
			command.push_back(argument);
		}
		m_IsConfiguring = ReadText(m_Folder / s_Notes) != notes;
		if (!m_IsConfiguring)
		{
			GoOn();
			return;
		}
		// CMake keeps its first compiler, so other arguments need an empty folder. Only one that CMake has made is deleted
		std::error_code error;
		if (fs::exists(m_Folder / "CMakeCache.txt", error)) fs::remove_all(m_Folder, error);
		if (OnLine) OnLine(BuildLevel::Note, "CMake prepares the build in " + Paths::ToUtf8(m_Folder));
		Run(command);
	}

	void GameBuild::StartAgain()
	{
		Stop();
		std::error_code error;
		fs::remove(m_Folder / s_Notes, error);
		Start();
	}

	void GameBuild::Stop()
	{
		if (!IsWorking()) return;
		m_WantsAnother = false;
		m_Process.Stop();
		if (OnLine) OnLine(BuildLevel::Warning, "The build was stopped");
		End(BuildState::Failed);
	}

	void GameBuild::Run(const std::vector<std::string>& command)
	{
		// GetBuildLevel() only knows English
		if (m_Process.Start(command, { { "LC_ALL", "C.UTF-8" }, { "VSLANG", "1033" } })) return;
		TakeLine(command.front() + ": error: this program cannot be started. Is it installed, and is its folder in PATH?");
		End(BuildState::Failed);
	}

	// CMake is done, or has nothing to do
	void GameBuild::GoOn()
	{
		m_IsConfiguring = false;
		const unsigned int threads = std::max(std::thread::hardware_concurrency(), 2u) - 1;  // One stays for the editor
		Run({ "cmake", "--build", Paths::ToUtf8(m_Folder), "--config", GetType(), "--parallel", std::to_string(threads) });
	}

	void GameBuild::End(BuildState state)
	{
		m_State = state;
		m_Rest.clear();
		if (OnEnd) OnEnd();
	}

```

- **CMake keeps its first compiler.** If you change it in the preferences, the build folder has to begin again. The file `editor-arguments.txt` says what CMake was called with. If the arguments are the same, CMake does not run at all.
- **We only delete a folder that CMake has made.** `CMakeCache.txt` proves it. If somebody has a folder `build/editor` with other things in it, they stay.
- **The language.** GCC writes "Fehler:" on a German system. `LC_ALL` and `VSLANG` ask the tools for English.
- **`--parallel`** leaves one thread for the editor.

**Continue `Editor/src/Core/GameBuild.cpp`:**

```cpp
	// ----- In each frame -----

	void GameBuild::Update(double now)
	{
		if (!m_IsPossible) return;
		if (IsWorking())
			TakeOutput();
		else if (m_WantsAnother)
			Start();
		else
			LookForChanges(now);
	}

	void GameBuild::TakeOutput()
	{
		m_Rest += m_Process.Read();
		const bool hasEnded = !m_Process.IsRunning();
		if (hasEnded && !m_Rest.empty() && !m_Rest.ends_with('\n')) m_Rest += '\n';
		size_t begin = 0;
		for (size_t end = 0; (end = m_Rest.find('\n', begin)) != std::string::npos; begin = end + 1)
		{
			std::string line = m_Rest.substr(begin, end - begin);
			while (line.ends_with('\r')) line.pop_back();
			TakeLine(line);
		}
		m_Rest.erase(0, begin);
		if (!hasEnded) return;

		if (m_Process.GetExitCode() != 0)
		{
			if (m_IsConfiguring && OnLine && m_Mistakes.empty()) OnLine(BuildLevel::Error, "CMake has failed");
			End(BuildState::Failed);
		}
		else if (m_IsConfiguring)
		{
			std::string notes;
			for (const std::string& argument : GetArguments()) notes += argument + "\n";
			std::ofstream(m_Folder / s_Notes, std::ios::binary) << notes;
			GoOn();
		}
		else
			End(BuildState::Done);
	}

	void GameBuild::TakeLine(std::string line)
	{
		if (line.empty()) return;
		// "src/Game.cpp:12: error" is easier to read than the complete path. FindFile() knows where it is
		for (const std::string& folder : { Paths::ToUtf8(m_Project / ""), Paths::ToUtf8((m_Project / "").generic_u8string()) })
			for (size_t place = 0; (place = line.find(folder, place)) != std::string::npos;) line.erase(place, folder.size());
		if (const auto progress = GetBuildProgress(line)) m_Progress = *progress;
		const BuildLevel level = GetBuildLevel(line);
		if (level == BuildLevel::Error && !m_Mistakes.insert(line).second) return;
		if (level == BuildLevel::Warning && !m_Warnings.insert(line).second) return;
		if (OnLine) OnLine(level, line);
	}

	void GameBuild::LookForChanges(double now)
	{
		if (m_Look.valid())
		{
			if (m_Look.wait_for(std::chrono::seconds(0)) != std::future_status::ready) return;
			// The same in two looks: nobody is still saving
			const uint64_t seen = m_Look.get();
			const bool isQuiet = std::exchange(m_Seen, seen) == seen;
			if (m_Built == 0) m_Built = seen;
			if (Options.WhenSaved && isQuiet && seen != m_Built) Start();
			return;
		}
		if (now < m_NextLook) return;
		m_NextLook = now + 0.5;
		m_Look = std::async(std::launch::async, GetCodeStamp, m_Project);
	}

```

- **`LookForChanges()`** runs twice per second, in a thread, because a project can have thousands of files. It builds only if two looks see the same. If you save ten files with one key, the first look may see only four of them.
- **A change during a build** is not lost. `m_Built` is the stamp from the beginning of the build, so the look after it sees another number.
- **`m_Built` is set even if the build fails.** Otherwise, a file with a mistake would be built again and again until you correct it.

**Continue `Editor/src/Core/GameBuild.cpp`:**

```cpp
	// ----- What the build has made -----

	fs::path GameBuild::FindLibrary() const
	{
		// Visual Studio has a folder for each type, so there can be several. The newest one counts
		fs::path newest;
		fs::file_time_type newestTime;
		std::error_code error;
		fs::recursive_directory_iterator i(m_Folder, error);
		for (const fs::recursive_directory_iterator end; !error && i != end; i.increment(error))
		{
			const std::string name = Paths::ToUtf8(i->path().filename());
			if (name == "CMakeFiles") i.disable_recursion_pending();
			if (!name.ends_with(".paths.json")) continue;
			const fs::path library = Paths::ReadGameLibrary(i->path(), m_ProjectFile);
			std::error_code missing;
			const fs::file_time_type time = fs::last_write_time(fs::path(library) += ".stamp", missing);  // Chapter 66e
			if (library.empty() || missing || (!newest.empty() && time <= newestTime)) continue;
			newest = library;
			newestTime = time;
		}
		return newest;
	}

	fs::path GameBuild::FindFile(const std::string& name) const
	{
		const fs::path file(std::u8string(name.begin(), name.end()));
		for (const fs::path& folder : { m_Project, m_Folder })
		{
			std::error_code error;
			if (fs::is_regular_file(folder / file, error)) return (folder / file).lexically_normal();  // A complete path replaces the folder
		}
		return {};
	}

	void GameBuild::DescribeOptions(VizEngine::FieldFile& file)
	{
		file.AddGroup("Code", Options)
			.Field("Build at the Start", &BuildOptions::AtOpening).Help("When a project is opened. Only what has changed")
			.Field("Build After Saving", &BuildOptions::WhenSaved).Help("As soon as another program has written a source file")
			.Choice("Build Type", &BuildOptions::Type, { std::begin(s_Types), std::end(s_Types) }).Help("Debug: slow, but the debugger shows everything. Another type builds everything again")
			.Field("Show the Console", &BuildOptions::ShowConsole).Help("After a mistake")
			.Field("Compiler", &BuildOptions::Compiler).Help("Such as clang++. Empty: the kind that has built the editor. The engine refuses games from other kinds")
			.Field("Arguments for CMake", &BuildOptions::Arguments).Help("Such as -G Ninja")
			.Field("Code Editor", &BuildOptions::CodeEditor).Help("A command with {file} and {line}, such as: code --goto {file}:{line}. Empty: the first one of VS Code, VSCodium, CLion, Kate and Sublime Text that is there");
	}
}
```

The `.stamp` file is written after the library is complete (**Chapter 66e**). Without one, the library may be half-written, and we do not touch it.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/FileImport.h
     src/Core/FolderList.cpp
     src/Core/FolderList.h
+    src/Core/GameBuild.cpp
+    src/Core/GameBuild.h
     src/Core/GameScreen.cpp
     src/Core/GameScreen.h
     src/Core/Gizmo.cpp
...
 )
 target_link_libraries(EditorCore PUBLIC VizEngineImGui)  # Only Style.cpp needs it, and draws nothing (Chapter 67d)
 target_include_directories(EditorCore PUBLIC src)
+target_compile_definitions(EditorCore PRIVATE EDITOR_BUILD_TYPE="$<CONFIG>")  # GameBuild.cpp (Chapter 72j)

 # The program: panels, menus and keys
 add_executable(Editor
```

---

## Step 6: From a Line to the Code

**Update `Editor/src/Core/LogHistory.h`:**

```diff
 		void Read(std::deque<LogLine>& lines, uint64_t& version);

 		void Clear();
+		void Forget(const std::string& logger);  // Chapter 72j

 	protected:
 		// spdlog calls both of them, and locks before
```

**Update `Editor/src/Core/LogHistory.cpp`:**

```diff
 		m_Version++;
 	}

+	void LogHistory::Forget(const std::string& logger)
+	{
+		const std::lock_guard<std::mutex> lock(mutex_);
+		std::erase_if(m_Lines, [&](const LogLine& line) { return line.Logger == logger; });
+		m_Version++;
+	}
+
 	std::vector<CountedLine> MergeEqual(const std::vector<CountedLine>& lines)
 	{
 		// From the end, because the newest one of them stays
```

**Update `Editor/src/Panels/ConsolePanel.h`:**

```diff

 #include <imgui.h>

+#include <functional>
 #include <memory>
+#include <string>

 namespace Editor
 {
...

 		void Clear() { m_History->Clear(); }  // Chapter 71f

+		// Chapter 72j
+		void Forget(const std::string& logger) { m_History->Forget(logger); }
+		/** Scrolls to its first error, if there is one. */
+		void ShowError(const std::string& logger) { m_ShowErrorOf = logger; }
+		std::function<std::string(const std::string& line)> FindPlace;  // Such as "Game.cpp, line 12", or empty
+		std::function<void(const std::string& line)> OpenPlace;
+
 	private:
 		std::shared_ptr<LogHistory> m_History;
 		std::deque<LogLine> m_Lines;
...

 		// What the panel shows. Made again only if one of its reasons changes (Chapter 67c)
 		void ChooseLines();
+		void OfferPlace(const std::string& line);  // Chapter 72j
+		std::string m_ShowErrorOf;  // Empty: nobody has asked
 		std::vector<CountedLine> m_Shown;
 		ConsoleOptions m_ShownOptions;

```

**Update `Editor/src/Panels/ConsolePanel.cpp`:**

```diff

 #include "ConsolePanel.h"

+#include <algorithm>
 #include <string>
+#include <utility>
 #include <vector>

 namespace Editor
...
 			ImGui::PushFont(appearance.GetCodeFont(), 0.0f);  // 0: the same size

 			// A thousand lines, but only those that fit into the panel cost time
+			const LogLine* hovered = nullptr;  // Chapter 72j
 			ImGuiListClipper clipper;
 			clipper.Begin(static_cast<int>(m_Shown.size()));
 			while (clipper.Step())
...
 					ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(color.x, color.y, color.z, 1.0f));
 					ImGui::TextUnformatted(line->Text.c_str());
 					ImGui::PopStyleColor();
+					if (ImGui::IsItemHovered())
+						hovered = line;
 				}
 			}

 			ImGui::PopFont();
+			if (hovered)
+				OfferPlace(hovered->Text);

 			// Follow the end, unless somebody has scrolled up to read
 			if (ImGui::GetScrollY() >= ImGui::GetScrollMaxY())
 				ImGui::SetScrollHereY(1.0f);
+
+			// Chapter 72j
+			const std::string logger = std::exchange(m_ShowErrorOf, "");
+			const auto error = std::find_if(m_Shown.begin(), m_Shown.end(), [&](const CountedLine& each) { return each.Line->Logger == logger && each.Line->Level >= spdlog::level::err; });
+			if (error != m_Shown.end())
+				ImGui::SetScrollY(static_cast<float>(error - m_Shown.begin()) * ImGui::GetTextLineHeightWithSpacing());
 		}
 		ImGui::EndChild();
 		ImGui::End();
+	}
+
+	// Chapter 72j. Only for the line below the mouse, because looking for a place in all of them is slow
+	void ConsolePanel::OfferPlace(const std::string& line)
+	{
+		const std::string place = FindPlace ? FindPlace(line) : "";
+		if (place.empty()) return;
+		ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
+		ImGui::SetTooltip("Double click: open %s", place.c_str());
+		if (ImGui::IsMouseDoubleClicked(ImGuiMouseButton_Left))
+			OpenPlace(line);
 	}

 	void ConsolePanel::ChooseLines()
```

- **The console does not know the build.** It asks `FindPlace` whether a line has a place, and shows what it gets. A shader error could use the same way.
- **`ShowError()`** goes to the first mistake. One missing semicolon can give fifty more messages, and the first one is almost always the one to correct. The console would show the last one, because it follows the end.

---

## Step 7: Putting It Together

**Update `Editor/src/Icons.h`:**

```diff
 {
 	inline constexpr const char* Add = "\xEF\x81\xA7";         // f067 plus
 	inline constexpr const char* Back = "\xEF\x81\xA0";        // f060 arrow-left
+	inline constexpr const char* Build = "\xEF\x9B\xA3";       // f6e3 hammer
 	inline constexpr const char* Bulb = "\xEF\x83\xAB";        // f0eb lightbulb
 	inline constexpr const char* Camera = "\xEF\x80\xBD";      // f03d video
 	inline constexpr const char* Circle = "\xEF\x86\x92";      // f192 circle-dot
```

**Create `Editor/src/CodeCommands.h`:**

```cpp
// Editor/src/CodeCommands.h
// Chapter 72j: Building the Code — commands for the code of the project, and what the user sees of a build.

#pragma once

#include "Commands.h"
#include "Core/GameBuild.h"
#include "Core/Theme.h"

#include <VizEngine/Core/FieldFile.h>

#include <spdlog/logger.h>

#include <functional>
#include <memory>
#include <string>
#include <vector>

namespace Editor
{
	class ConsolePanel;
	class SceneFiles;

	class CodeCommands
	{
	public:
		CodeCommands(SceneFiles& files, ConsolePanel& console);

		/** In OnCreate(), after the options are loaded. Gives the engine the game of the last build, and starts the next one. */
		void Create(std::function<void()> showConsole);

		void AddCommands(std::vector<Command>& commands);
		void DescribeOptions(VizEngine::FieldFile& file) { m_Build.DescribeOptions(file); }

		/** In each frame. Also draws the state into the menu bar. */
		void Update(const Theme& theme);

		bool IsWorking() const { return m_Build.IsWorking(); }

	private:
		void OnEnd();
		void ShowMistake();
		void DrawState(const Theme& theme);
		void Open(const std::filesystem::path& path, int line);

		SceneFiles& m_Files;
		ConsolePanel& m_Console;
		GameBuild m_Build;
		std::shared_ptr<spdlog::logger> m_Log;  // Writes where the others do, under a name of its own
		std::function<void()> m_ShowConsole;
	};
}
```

**Create `Editor/src/CodeCommands.cpp`:**

```cpp
// Editor/src/CodeCommands.cpp

#include "CodeCommands.h"
#include "Core/Programs.h"
#include "Icons.h"
#include "Panels/ConsolePanel.h"
#include "SceneFiles.h"

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Engine.h>
#include <VizEngine/Log.h>

#include <imgui.h>
#include <spdlog/fmt/fmt.h>

#include <utility>

namespace Editor
{
	using VizEngine::Engine;
	using VizEngine::Paths;

	static constexpr const char* s_Source = "Build";  // In the console

	static std::string Count(size_t count, const char* what) { return fmt::format("{} {}{}", count, what, count == 1 ? "" : "s"); }

	// Who has opened the project with a paths file also builds it. That file names the library
	static std::filesystem::path FindOurPackage() { return Paths::GetGameLibrary().empty() ? FindPackage(Paths::GetProgramFile()) : std::filesystem::path(); }

	CodeCommands::CodeCommands(SceneFiles& files, ConsolePanel& console)
		: m_Files(files), m_Console(console), m_Build(Paths::GetProjectFile(), FindOurPackage())
	{
	}

	void CodeCommands::Create(std::function<void()> showConsole)
	{
		m_ShowConsole = std::move(showConsole);
		const std::vector<spdlog::sink_ptr>& sinks = VizEngine::Log::GetClientLogger()->sinks();
		m_Log = std::make_shared<spdlog::logger>(s_Source, sinks.begin(), sinks.end());

		m_Console.FindPlace = [this](const std::string& line)
		{
			const auto place = FindCodePlace(line);
			const std::filesystem::path file = place ? m_Build.FindFile(place->File) : std::filesystem::path();
			return file.empty() ? "" : fmt::format("{}, line {}", Paths::ToUtf8(file.filename()), place->Line);
		};
		m_Console.OpenPlace = [this](const std::string& line)
		{
			if (const auto place = FindCodePlace(line)) Open(m_Build.FindFile(place->File), place->Line);
		};

		m_Build.OnStart = [this] { m_Console.Forget(s_Source); };  // Its mistakes may be corrected now
		m_Build.OnLine = [this](BuildLevel level, const std::string& line)
		{
			m_Log->log(level == BuildLevel::Error ? spdlog::level::err : level == BuildLevel::Warning ? spdlog::level::warn : spdlog::level::info, "{}", line);
		};
		m_Build.OnEnd = [this] { OnEnd(); };

		if (!m_Build.IsPossible())
		{
			if (Paths::GetGameLibrary().empty() && HasGameCode(Paths::GetProjectFile().parent_path()))
				VP_WARN("The code of this project cannot be built. There is no lib/cmake/VizPsyche next to the folder of the editor");
			return;
		}
		if (const std::filesystem::path library = m_Build.FindLibrary(); !library.empty())
			Engine::Get().LoadGame(library);
		if (m_Build.Options.AtOpening)
			m_Build.Start();
	}

```

- **The log has a third name.** Until now, lines came from the engine or from the game. The build is "Build", with the same sinks as the others. So its lines are also in the log file, and `Forget("Build")` removes only them when the next build begins.
- **The game of the last build is loaded at once.** Then you can play while the new build is still running. If nothing has changed, that build ends after a moment, and nothing is loaded twice.
- **A project that was opened with a paths file is not built.** This file names its library, so somebody else takes care of it.

**Continue `Editor/src/CodeCommands.cpp`:**

```cpp
	void CodeCommands::AddCommands(std::vector<Command>& commands)
	{
		const auto isPossible = [this] { return m_Build.IsPossible(); };
		commands.push_back({ "Game", "Build", "Ctrl+B", [this] { m_Build.Start(); }, {}, isPossible });
		commands.back().Icon = [] { return Icons::Build; };
		commands.push_back({ "Game", "Build Everything Again", "", [this] { m_Build.StartAgain(); }, {}, isPossible });
		commands.push_back({ "Game", "Stop the Build", "", [this] { m_Build.Stop(); }, {}, [this] { return m_Build.IsWorking(); } });
		commands.push_back({ "Game", "Open the Code", "", [this] { Open(Paths::GetProjectFile().parent_path(), 0); } });
	}

	void CodeCommands::Open(const std::filesystem::path& path, int line)
	{
		if (!OpenCode(m_Build.Options.CodeEditor, Paths::ToUtf8(path), line))
			m_Files.ShowMessage(m_Build.Options.CodeEditor.empty() ? "No code editor was found. Write the command of yours into the preferences, at Code."
				: "The code editor cannot be started. Its command is in the preferences, at Code.");
	}

	void CodeCommands::OnEnd()
	{
		if (m_Build.GetState() == BuildState::Failed)
		{
			if (m_Build.Options.ShowConsole && m_Build.CountMistakes() > 0) ShowMistake();
			return;
		}
		const std::filesystem::path library = m_Build.FindLibrary();
		if (library.empty())
			m_Log->warn("The build has made no game. CMakeLists.txt needs vizpsyche_add_game() with the file of this project");
		else if (library != Paths::GetGameLibrary())
			Engine::Get().LoadGame(library);  // Otherwise the engine notices the new build itself (Chapter 66e)
	}

	void CodeCommands::ShowMistake()
	{
		m_ShowConsole();
		m_Console.ShowError(s_Source);
	}

```

`OnEnd()` calls `LoadGame()` only for the first library, or for one in another place. After that, the engine watches the file itself (**Chapter 66e**).

**Continue `Editor/src/CodeCommands.cpp`:**

```cpp
	void CodeCommands::Update(const Theme& theme)
	{
		m_Build.Update(ImGui::GetTime());
		DrawState(theme);
	}

	void CodeCommands::DrawState(const Theme& theme)
	{
		const size_t mistakes = m_Build.CountMistakes(), warnings = m_Build.CountWarnings();
		const bool hasFailed = m_Build.GetState() == BuildState::Failed;
		if (!m_Build.IsWorking() && !hasFailed && warnings == 0) return;
		if (!ImGui::BeginMainMenuBar()) return;  // It goes on after the buttons of the game

		if (m_Build.IsWorking())
		{
			const float progress = m_Build.GetProgress();
			const std::string text = progress > 0.0f ? fmt::format("Building {:.0f} %", 100.0f * progress) : "Building...";
			ImGui::ProgressBar(progress, ImVec2(10.0f * ImGui::GetFontSize(), 0.0f), text.c_str());
		}
		else
		{
			const glm::vec3 color = hasFailed ? theme.Error : theme.Warning;
			ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(color.r, color.g, color.b, 1.0f));
			ImGui::Text("%s %s", Icons::Warning, (mistakes > 0 ? Count(mistakes, "mistake") : hasFailed ? "Not built" : Count(warnings, "warning")).c_str());
			ImGui::PopStyleColor();
		}
		if (ImGui::IsItemHovered())
			ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
		ImGui::SetItemTooltip("Code of the game. Click: show the console");
		if (ImGui::IsItemClicked())
			ShowMistake();
		ImGui::EndMainMenuBar();
	}
}
```

**Update `Editor/src/EditorApp.h`:**

```diff
 #pragma once

 #include "Appearance.h"
+#include "CodeCommands.h"
 #include "Commands.h"
 #include "Core/IdleTimer.h"
 #include "Core/Layout.h"
...
 		FileCommands m_FileCommands{ m_SceneFiles, m_Assets, m_Visibility };  // Chapter 72d
 		ImportWindow m_Import{ m_SceneFiles, m_Assets, m_Viewport };  // Chapter 72e

+		CodeCommands m_Code{ m_SceneFiles, m_Console };  // Chapter 72j
+
 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
 		bool m_ResetLayout = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Appearance.LoadFonts();
 		AddCommands();
 		LoadPreferences();
+		m_Code.Create([this]  // Chapter 72j
+		{
+			if (!m_Whole.empty()) return;
+			m_Open.Console = true;
+			ImGui::SetWindowFocus(ConsolePanel::Name);  // To the front of its tabs
+		});

 		// OnUpdate() is too late, because the frame of ImGui has begun by then (Chapter 67d)
 		ImGuiContextHook hook;
...
 		m_Hierarchy.DrawMenu = [this](bool isOnLine) { m_Entities.DrawMenu(m_Commands, isOnLine); };
 		AddTools();  // Chapter 71d
 		AddPlayCommands();  // Chapter 71f
+		m_Code.AddCommands(m_Commands);  // Chapter 72j
 		addSwitch("View", "Grid", "G", m_Viewport.Grid.Show);  // Chapter 71b
 		addSwitch("View", "Icons", "", m_Viewport.Icons.Show);
 		addSwitch("View", "All Shapes", "Ctrl+L", m_Viewport.Options.ShowShapes);
...
 		m_Layouts.DescribeOptions(m_File);
 		m_SceneFiles.DescribeOptions(m_File);
 		m_Play.DescribeOptions(m_File);  // Chapter 71f
+		m_Code.DescribeOptions(m_File);  // Chapter 72j
 		DescribePanels(m_File, m_Open);

 		m_File.Load();
...
 		if (m_Viewport.FrameColor)
 			ImGui::PopStyleColor();
 		DrawPlayBar();
+		m_Code.Update(m_Appearance.GetTheme());  // Chapter 72j
 		m_Entities.Draw(m_Appearance.GetTheme());
 		m_ResetLayout |= m_Layouts.DrawMenu(m_Open);
 		// A key without Ctrl may be a command now, but not while it moves the camera (Chapter 67c).
...
 		// The trail has everything that ImGui got from mouse and keyboard for this frame
 		const bool hasInput = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown() || m_Import.IsBusy();
 		m_Assets.Pictures.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving(), !m_Play.IsActive());  // Chapter 72b
-		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving() || m_Play.IsPlaying() || m_Assets.Pictures.IsWorking(), m_HasFocus);
+		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving() || m_Play.IsPlaying() || m_Assets.Pictures.IsWorking() || m_Code.IsWorking(), m_HasFocus);
 		Engine::Get().SetIdleWait(m_Idle.GetWait());
 	}

```

A build keeps the editor awake. The idle timer would let the window sleep until the next event, and then nobody would read the pipe.

**Update `Editor/src/Main.cpp`:**

```diff
 	config.Width = 1600;
 	config.Height = 900;
 	config.SceneInWindow = false;  // The viewport shows it
+	config.NeedsGame = false;      // Its code can have a mistake that somebody wants to correct (Chapter 72j)

 	std::optional<std::string> next;  // The argument for another start of this program
 	std::unique_ptr<VizEngine::Application> app;
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/EditorApp.h
     src/Appearance.cpp
     src/Appearance.h
+    src/CodeCommands.cpp
+    src/CodeCommands.h
     src/EntityCommands.cpp
     src/EntityCommands.h
     src/FileCommands.cpp
```

---

## Step 8: Tests

A test should not need an engine and eight seconds for each build. So these tests have a small package of their own. Its `vizpsyche_add_game()` compiles nothing. It writes an empty file as the library, and complains if the code contains the word "mistake". But CMake and the build system are the real ones, and `GameBuild` sees no difference. `cmake -E` can print text, wait and read files on every system, and is a good program for the tests of `Process`.

**Create `Tests/src/BuildTests.cpp`:**

```cpp
// Tests/src/BuildTests.cpp
// Chapter 72j: Building the Code — programs that work for us, what compilers write, and when the game is built.

#include <doctest.h>

#include <Core/BuildOutput.h>
#include <Core/GameBuild.h>
#include <Core/LogHistory.h>
#include <Core/Programs.h>

#include <VizEngine/Core/Paths.h>

#include <spdlog/spdlog.h>

#include <chrono>
#include <filesystem>
#include <fstream>
#include <memory>
#include <string>
#include <thread>
#include <utility>
#include <vector>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

static std::string ReadAll(Process& process)
{
	std::string text;
	for (int i = 0; i < 2000 && process.IsRunning(); i++)
	{
		text += process.Read();
		std::this_thread::sleep_for(std::chrono::milliseconds(5));
	}
	return text;
}

// ----- Programs -----

TEST_CASE("A process gives its text and its exit code")
{
	Process process;
	REQUIRE(process.Start({ "cmake", "-E", "echo", "two words" }));
	CHECK(process.IsRunning());
	CHECK(ReadAll(process).find("two words") == 0);
	CHECK(process.GetExitCode() == 0);

	REQUIRE(process.Start({ "cmake", "-E", "cat", "no such file" }));
	CHECK(ReadAll(process).find("no such file") != std::string::npos);  // An error is in the same text
	CHECK(process.GetExitCode() != 0);

	CHECK_FALSE(process.Start({ "vizpsyche-no-such-program" }));
	CHECK_FALSE(process.IsRunning());
}

TEST_CASE("A process gets our variables")
{
	Process process;
	REQUIRE(process.Start({ "cmake", "-E", "environment" }, { { "VIZPSYCHE_TEST", "a b" } }));
	CHECK(ReadAll(process).find("VIZPSYCHE_TEST=a b") != std::string::npos);
}

TEST_CASE("A lot of text does not get stuck in the pipe")
{
	const fs::path file = fs::temp_directory_path() / "VizPsycheBuildTests.txt";
	std::ofstream(file, std::ios::binary) << std::string(3'000'000, 'x');
	Process process;
	REQUIRE(process.Start({ "cmake", "-E", "cat", Paths::ToUtf8(file) }));
	CHECK(ReadAll(process).size() == 3'000'000);
	fs::remove(file);
}

TEST_CASE("Stopping a process does not wait for its end")
{
	Process process;
	REQUIRE(process.Start({ "cmake", "-E", "sleep", "30" }));
	const auto begin = std::chrono::steady_clock::now();
	process.Stop();
	CHECK_FALSE(process.IsRunning());
	CHECK(std::chrono::steady_clock::now() - begin < std::chrono::seconds(5));
}

#ifndef _WIN32
TEST_CASE("Stopping a process also stops what it has started")
{
	const fs::path file = fs::temp_directory_path() / "VizPsycheBuildTests.txt";
	fs::remove(file);
	Process process;
	REQUIRE(process.Start({ "sh", "-c", "(sleep 0.5; touch '" + Paths::ToUtf8(file) + "') & wait" }));
	process.Stop();
	std::this_thread::sleep_for(std::chrono::milliseconds(800));
	CHECK_FALSE(fs::exists(file));
}
#endif

TEST_CASE("A command is divided at its spaces")
{
	using List = std::vector<std::string>;
	CHECK(SplitCommand("code --goto {file}:{line}") == List{ "code", "--goto", "{file}:{line}" });
	CHECK(SplitCommand("  \"C:/My Tools/edit.exe\"   -n \"\" ") == List{ "C:/My Tools/edit.exe", "-n", "" });
	CHECK(SplitCommand("-DA=\"b c\"") == List{ "-DA=b c" });
	CHECK(SplitCommand("   ").empty());
	CHECK(FindProgram("cmake"));
	CHECK_FALSE(FindProgram("vizpsyche-no-such-program"));
	CHECK_FALSE(OpenCode("vizpsyche-no-such-program {file}", "a.cpp", 1));
}

// ----- What the tools write -----

TEST_CASE("Mistakes and warnings of all tools are known")
{
	for (const char* line : {
		"/home/me/src/a.cpp:12:5: error: 'x' was not declared in this scope",
		"/home/me/src/a.cpp:1:10: fatal error: b.h: No such file or directory",
		"C:\\me\\a.cpp(12,5): error C2065: 'x': undeclared identifier [C:\\me\\Game.vcxproj]",
		"Game.obj : error LNK2019: unresolved external symbol",
		"/usr/bin/ld: a.cpp:(.text+0x5): undefined reference to `Run()'",
		"CMake Error at CMakeLists.txt:5 (find_package):" })
	{
		CAPTURE(line);
		CHECK(GetBuildLevel(line) == BuildLevel::Error);
	}
	CHECK(GetBuildLevel("a.cpp:1:2: warning: unused variable 'error'") == BuildLevel::Warning);
	CHECK(GetBuildLevel("CMake Warning (dev) at CMakeLists.txt:5 (x):") == BuildLevel::Warning);
	CHECK(GetBuildLevel("[2/4] Building CXX object error.cpp.o") == BuildLevel::Note);
	CHECK(GetBuildLevel("compilation terminated due to -fmax-errors=1.") == BuildLevel::Note);
}

TEST_CASE("Make and Ninja say how far they are")
{
	CHECK(GetBuildProgress("[ 50%] Building CXX object").value() == doctest::Approx(0.5f));
	CHECK(GetBuildProgress("[100%] Built target Game").value() == doctest::Approx(1.0f));
	CHECK(GetBuildProgress("[3/12] Linking").value() == doctest::Approx(0.25f));
	for (const char* line : { "", "[", "[1/0] x", "[abc]", "Building 50%", "[1/2 x", "[12:30:05] text" })
	{
		CAPTURE(line);
		CHECK_FALSE(GetBuildProgress(line));
	}
}

TEST_CASE("A line names a place in the code")
{
	const auto check = [](const char* line, const std::string& file, int number)
	{
		CAPTURE(line);
		const auto place = FindCodePlace(line);
		REQUIRE(place);
		CHECK(place->File == file);
		CHECK(place->Line == number);
	};
	check("/home/me/my game/a.cpp:12:5: error: x", "/home/me/my game/a.cpp", 12);
	check("src/a.h:7: warning: x", "src/a.h", 7);
	check("C:\\me\\a.cpp(12,5): error C2065: x", "C:\\me\\a.cpp", 12);
	check("  C:\\me\\a.cpp(12): warning C4100: x", "C:\\me\\a.cpp", 12);
	check("C:/me/a.cpp:3:1: error: x", "C:/me/a.cpp", 3);
	check("In file included from /me/a.cpp:2:", "/me/a.cpp", 2);
	check("                 from /me/b.cpp:4:", "/me/b.cpp", 4);
	check("CMake Error at CMakeLists.txt:5 (find_package):", "CMakeLists.txt", 5);
	for (const char* line : { "", "[12:30:05] text", "12:30:05 a", "[1/2] Building a.cpp.o", "Game loaded: /me/Game.so", "ninja: build stopped: subcommand failed." })
	{
		CAPTURE(line);
		CHECK_FALSE(FindCodePlace(line));
	}
}

TEST_CASE("The console forgets the lines of one source")
{
	const auto history = std::make_shared<LogHistory>();
	spdlog::logger build("Build", history), game("Client", history);
	build.error("old mistake");
	game.info("hello");
	history->Forget("Build");
	std::deque<LogLine> lines;
	uint64_t version = 0;
	history->Read(lines, version);
	REQUIRE(lines.size() == 1);
	CHECK(lines[0].Text == "hello");
}

// ----- Building -----

// A package without a compiler: its game is an empty file
struct BuildFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheGameBuildTests";
	fs::path Project = Folder / "my game";
	std::unique_ptr<GameBuild> Build;
	std::vector<std::pair<BuildLevel, std::string>> Lines;
	int Starts = 0;
	int Ends = 0;
	double Now = 0.0;

	BuildFixture()
	{
		fs::remove_all(Folder);
		Write("engine/lib/cmake/VizPsyche/VizPsycheConfig.cmake", R"(
			function(vizpsyche_add_game target project)
				foreach(source IN LISTS ARGN)
					file(STRINGS "${source}" text)
					if(text MATCHES "mistake")
						message(STATUS "x")
						message(FATAL_ERROR "The compiler does not like ${CMAKE_CURRENT_SOURCE_DIR}/${source}")
					endif()
				endforeach()
				set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${ARGN})
				set(out "${CMAKE_CURRENT_BINARY_DIR}")
				file(WRITE "${out}/${target}.so" "")
				file(WRITE "${out}/${target}.so.stamp" "")
				file(WRITE "${out}/${target}.paths.json" "{ \"project\": \"${CMAKE_CURRENT_SOURCE_DIR}/${project}\", \"library\": \"${out}/${target}.so\" }")
			endfunction()
		)");
		Write("my game/Game.vizproject", R"({ "name": "Game" })");
		Write("my game/CMakeLists.txt", "cmake_minimum_required(VERSION 3.21)\nproject(Game LANGUAGES NONE)\nfind_package(VizPsyche REQUIRED)\nvizpsyche_add_game(Game Game.vizproject src/Game.cpp)\n");
		Write("my game/src/Game.cpp", "int a;");
		Open();
	}
	~BuildFixture()
	{
		Build.reset();
		fs::remove_all(Folder);
	}

	void Write(const std::string& path, const std::string& text) const
	{
		fs::create_directories((Folder / path).parent_path());
		std::ofstream(Folder / path, std::ios::binary) << text;
	}
	// As if the editor had been started again
	void Open()
	{
		Build = std::make_unique<GameBuild>(Project / "Game.vizproject", FindPackage(Folder / "engine/bin/Editor"));
		Build->OnStart = [this] { Starts++; Lines.clear(); };
		Build->OnLine = [this](BuildLevel level, const std::string& line) { Lines.emplace_back(level, line); };
		Build->OnEnd = [this] { Ends++; };
	}
	void Wait(int ends)
	{
		for (int i = 0; i < 4000 && Ends < ends; i++) Step(0.0);
	}
	void Step(double seconds)
	{
		Now += seconds;
		Build->Update(Now);
		std::this_thread::sleep_for(std::chrono::milliseconds(5));
	}
	// Enough looks at the source files to notice a change
	void Look() { for (int i = 0; i < 16; i++) Step(0.3); }
};

TEST_CASE_FIXTURE(BuildFixture, "The package is next to the folder of the program")
{
	CHECK(FindPackage(Folder / "engine/bin/Editor") == Folder / "engine");
	CHECK(FindPackage(Folder / "engine/bin/Debug/Editor.exe") == Folder / "engine");
	CHECK(FindPackage(Folder / "other/bin/Editor").empty());
}

TEST_CASE_FIXTURE(BuildFixture, "Only a game from the package can be built")
{
	CHECK(Build->IsPossible());
	CHECK_FALSE(GameBuild(Project / "Game.vizproject", {}).IsPossible());
	Write("my game/CMakeLists.txt", "add_executable(Game a.cpp)");
	CHECK_FALSE(HasGameCode(Project));
	CHECK_FALSE(HasGameCode(Folder / "gone"));
	Open();
	Build->Start();
	CHECK(Build->GetState() == BuildState::None);
}

TEST_CASE_FIXTURE(BuildFixture, "A build makes the library of the game")
{
	CHECK(Build->FindLibrary().empty());
	Build->Start();
	CHECK(Build->IsWorking());
	Wait(1);
	CHECK(Build->GetState() == BuildState::Done);
	CHECK(Build->CountMistakes() == 0);
	CHECK(Build->FindLibrary() == Project / "build/editor/Game.so");

	// While the build writes, there is no stamp
	fs::remove(Project / "build/editor/Game.so.stamp");
	CHECK(Build->FindLibrary().empty());
}

TEST_CASE_FIXTURE(BuildFixture, "Other arguments begin with an empty folder, the same ones do not")
{
	Build->Start();
	Wait(1);
	Write("my game/build/editor/mark.txt", "");
	Open();
	Build->Start();
	Wait(2);
	CHECK(fs::exists(Project / "build/editor/mark.txt"));
	Build->Options.Type = 0;
	Build->Start();
	Wait(3);
	CHECK(Build->GetState() == BuildState::Done);
	CHECK_FALSE(fs::exists(Project / "build/editor/mark.txt"));
	Write("my game/build/editor/mark.txt", "");
	Build->StartAgain();
	Wait(4);
	CHECK_FALSE(fs::exists(Project / "build/editor/mark.txt"));
}

TEST_CASE_FIXTURE(BuildFixture, "A mistake is counted, and the file is found")
{
	Write("my game/src/Game.cpp", "mistake");
	Build->Start();
	Wait(1);
	CHECK(Build->GetState() == BuildState::Failed);
	REQUIRE(Build->CountMistakes() == 1);
	std::string line;
	for (const auto& [level, text] : Lines)
		if (level == BuildLevel::Error) line = text;
	for (const auto& [level, text] : Lines)
		if (level != BuildLevel::Note || text.find("does not like") != std::string::npos)
			CHECK(text.find(Paths::ToUtf8(Project)) == std::string::npos);  // The short path
	const auto place = FindCodePlace(line);
	REQUIRE(place);
	CHECK(fs::exists(Build->FindFile(place->File)));
	CHECK(Build->FindFile("src/Game.cpp") == Project / "src/Game.cpp");
	CHECK(Build->FindFile("gone.cpp").empty());

	Write("my game/src/Game.cpp", "int a;");
	Build->Start();
	CHECK(Build->CountMistakes() == 0);
	Wait(2);
	CHECK(Build->GetState() == BuildState::Done);
}

TEST_CASE_FIXTURE(BuildFixture, "Saving a file starts a build")
{
	Look();
	CHECK(Starts == 0);  // The state at the beginning is no change
	Write("my game/src/New.h", "int b;");
	Look();
	CHECK(Starts == 1);
	Wait(1);
	Look();
	CHECK(Starts == 1);
	Write("my game/assets/Notes.txt", "The assets are no code");
	Write("my game/build/Other.cpp", "");
	Write("my game/readme.md", "");
	Look();
	CHECK(Starts == 1);
	Build->Options.WhenSaved = false;
	fs::remove(Project / "src/New.h");
	Look();
	CHECK(Starts == 1);
	Build->Options.WhenSaved = true;
	Look();
	CHECK(Starts == 2);
}

TEST_CASE_FIXTURE(BuildFixture, "Two wishes during a build give one more build")
{
	Build->Start();
	Build->Start();
	Build->Start();
	Wait(2);
	Look();
	CHECK(Starts == 2);
	CHECK(Ends == 2);
}

TEST_CASE_FIXTURE(BuildFixture, "A build can be stopped")
{
	Build->Start();
	Build->Start();  // The second one is forgotten too
	Build->Stop();
	CHECK(Build->GetState() == BuildState::Failed);
	CHECK(Ends == 1);
	Look();
	CHECK(Starts == 1);
	Build->Start();
	Wait(2);
	CHECK(Build->GetState() == BuildState::Done);
}
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/FileImportTests.cpp
     src/TextureSetTests.cpp
     src/ProjectTests.cpp
+    src/BuildTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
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

1. **Open the project "First Game" from the last chapter**, or make a new one. A bar in the menu bar shows that it is built. You can move the camera meanwhile.
2. **Play it** when the bar is gone. The ball rolls with W, A, S and D, and the console has a line for each gem:

   ![The game runs in the game view. The red ball is in the middle of the floor. Gem 3 is not in the hierarchy any more, and the last line of the console says Collected a gem](../images/72j-play.png)

3. **Open the code** with Game > Open the Code. Change `Turn` in `Gem` from 120 to 600, and save the file. The bar comes back. In the next game, the gems turn faster.
4. **Remove a semicolon** and save:

   ![The console shows two lines with errors in red, each with the code below it. The menu bar says 2 mistakes. A small window at the mouse says Double click: open Gems.cpp, line 20](../images/72j-error.png)

   The menu bar counts the mistakes. Here, GCC gives two for one semicolon. The old game is still there, so you can go on with the scene.
5. **Double-click the red line.** Your code editor opens the file at this line. If nothing opens, write its command into Edit > Preferences > Code.
6. **Put the semicolon back** and save. The mistakes go away, without a click in the editor.
7. **Stop a build** with Game > Stop the Build. No compiler is left in the list of processes.
8. **Open the Sandbox.** The commands in the menu "Game" are gray. Its code belongs to the build of the engine.

---

## What Does It Cost?

Measured with the project "First Game", with 69 lines of code, on a Ryzen 9 7950X3D with Linux and GCC, in the build type RelWithDebInfo:

| Build | Time |
|---|---|
| CMake prepares the folder | 0.2 s |
| The first build | 8.1 s |
| Nothing has changed | 0.04 s |
| One file has changed | 8.1 s |

Almost all of the eight seconds go into the headers. `Game.h` includes the whole engine with its libraries, and the compiler reads them again for every file of the game.

---

## Limits of the Method

- **To open a project means to run it.** Its `CMakeLists.txt` can start any program, and the game is code too. Do not open projects from people that you do not trust. "Build at the Start" in the preferences switches off the build, but a library that is already there is still loaded.
- **A new engine needs a new start.** If you build the engine while the editor runs, the next build of the game uses the new headers with the old engine in memory. Start the editor again.
- **Two editors with the same project** build in the same folder at the same time.
- **The editor makes no new C++ files.** You add them yourself, and write them into `CMakeLists.txt`.
- **No debugger.** You can attach the one of your code editor to the editor process. On Windows, a debugger can keep the `.pdb` file open, and then the next build fails. We have not tried that.
- **Not tried with Visual Studio.** The Windows program passes the tests with CMake and Ninja in Wine, but has not compiled a game there. For several build types in one folder, we have used "Ninja Multi-Config" on Linux.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The build stops at the same place, and uses no CPU | Nobody reads the pipe, and it is full | Read in each frame, also in the background |
| The last lines are missing sometimes | Read first, and then asked for the end | Ask for the end first |
| Compilers go on after "Stop the Build" | Only CMake was ended | A process group, or a job |
| No mistakes are found on a system in another language | The rules look for "error:" | `LC_ALL` and `VSLANG` |
| "The game was built with another compiler" | CMake has taken another one than the engine | `GetUsualCompiler()`, or the compiler in the preferences |
| A mistake is built again every second | `m_Built` is only set after success | Set it when the build begins |
| A project with a mistake cannot be opened | The engine ends without its game | `NeedsGame = false` |
| The console shows the last mistake and not the first one | It follows the end | `ShowError()` |

---

## Milestone

**Chapter 72j Complete — Building the Code**

At this point, your editor has:

**Builds in the background**, when a project is opened, when a file is saved, and with Ctrl+B.

**Mistakes in the console**, with a double click that opens the code.

**A way from nothing to a running game** without a terminal: a new project, a build, Play.

---

## Exercises

1. **How long did it take?** Write a line such as "Built in 8.1 s" into the console after each build. The time belongs to `GameBuild`, and the text to `CodeCommands`. *Check:* the number fits your clock, and a build without changes says less than a second. Add a test that the time is not zero.
2. **The next mistake.** Give F4 a command that goes to the next mistake in the console, opens it in the code editor, and begins with the first one after the last. *Check:* put three mistakes into a file. Four times F4 opens three places, and then the first one again.
3. **A faster tool.** Install Ninja, and write `-G Ninja` into "Arguments for CMake". Split `Gems.cpp` into three files, and compare the time with the one of the usual tool. *Check:* the build folder begins again by itself after you have changed the option, and the bar counts files instead of percent in its steps.

---

## What's Next

You can make a game now without leaving the editor, except for its settings. The first scene, the size of the window and the keys are still in files that you have to edit by hand.

**Chapter 73: Project Settings** gives them a window in the editor.

> **Next:** [Chapter 73: Project Settings](73_ProjectSettings.md)

> **Previous:** [Chapter 72i: Creating and Opening Projects](72i_Projects.md)

> **Index:** [Table of Contents](INDEX.md)
