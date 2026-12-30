\newpage

# Chapter 1: Environment Setup

Before writing any engine code, we need a properly configured development environment. This chapter ensures you have all the tools installed and working.

---

## Required Tools

| Tool | Purpose | Minimum Version |
|------|---------|-----------------|
| **Visual Studio 2022** (Windows) | C++ compiler and IDE | 17.14 |
| **GCC** or **Clang** (Linux) | C++ compiler | GCC 11 or Clang 14 |
| **CMake** | Build system generator | 3.21 |
| **Git** | Version control | 2.30 |

On **Windows**, follow Steps 1 to 3. On **Linux**, install everything with your package manager, then go to Step 4:

```bash
# Debian, Ubuntu
sudo apt install build-essential cmake git

# Fedora
sudo dnf install gcc-c++ cmake git

# Arch
sudo pacman -S base-devel cmake git
```

---

## Step 1: Install Visual Studio 2022 (Windows)

Visual Studio provides the C++ compiler (MSVC) and debugger.

### Download

1. Go to [visualstudio.microsoft.com](https://visualstudio.microsoft.com/)
2. Download **Visual Studio 2022 Community** (free)
3. Run the installer

### Select Workloads

In the Visual Studio Installer, check:

- [x] **Desktop development with C++**

This installs:
- MSVC compiler
- Windows SDK
- CMake tools (optional, we'll use standalone CMake)
- Debugging tools

### Verify Installation

1. Open **x64 Native Tools Command Prompt for VS 2022** (search in Start menu). The plain "Developer Command Prompt" selects the 32-bit (x86) compiler.
2. Run:

```bash
cl
```

You should see output like:

```
Microsoft (R) C/C++ Optimizing Compiler Version 19.xx.xxxxx for x64
```

---

## Step 2: Install CMake (Windows)

CMake generates Visual Studio project files from our `CMakeLists.txt`.

### Download

1. Go to [cmake.org/download](https://cmake.org/download/)
2. Download **Windows x64 Installer** (.msi)
3. Run the installer

### Important: Add to PATH

During installation, select:

- [x] **Add CMake to the system PATH for all users**

### Verify Installation

Open a **new** terminal (Command Prompt or PowerShell) and run:

```bash
cmake --version
```

Expected output:

```
cmake version 3.28.1
```

(Version should be 3.21 or higher. The Visual Studio 2022 generator does not exist in older versions.)

---

## Step 3: Install Git (Windows)

Git manages our source code and downloads dependencies via submodules.

### Download

1. Go to [git-scm.com](https://git-scm.com/)
2. Download **Git for Windows**
3. Run the installer with default options

### Verify Installation

Open a terminal and run:

```bash
git --version
```

Expected output:

```
git version 2.43.0.windows.1
```

---

## Step 4: Create Project Directory

Choose a location for your engine. Avoid paths with spaces.

**Good:**
```
C:\dev\VizPsyche
D:\Projects\VizPsyche
```

**Avoid:**
```
C:\Users\John Doe\My Projects\VizPsyche   ← Spaces cause issues
```

### Create the Directory

```bash
# Windows
mkdir C:\dev
cd C:\dev
mkdir VizPsyche
cd VizPsyche

# Linux
mkdir -p ~/dev/VizPsyche
cd ~/dev/VizPsyche
```

Every later command in this book runs from this folder, the **project root**.

### Initialize Git Repository

```bash
git init
```

You should see:

```
Initialized empty Git repository in C:/dev/VizPsyche/.git/
```

(On Linux, the path starts with your home directory.)

---

## Step 5: Configure Git (Optional but Recommended)

Set your identity for commits:

```bash
git config user.name "Your Name"
git config user.email "your.email@example.com"
```

---

## Step 6: Create .gitignore

Create a file to exclude build artifacts from version control.

**Create `VizPsyche/.gitignore`:**

```gitignore
# Build directories
build/
out/
cmake-build-*/

# IDE files
.vs/
.vscode/
*.user
*.suo

# Compiled files
*.obj
*.exe
*.dll
*.lib
*.pdb
*.ilk
*.exp
*.o
*.so
*.a

# OS files
Thumbs.db
.DS_Store

# ImGui settings (regenerated)
imgui.ini
```

### Add and Commit

```bash
git add .gitignore
git commit -m "Initial commit: Add .gitignore"
```

---

## Verification Checklist

Before proceeding, verify each tool:

| Check | Command | Expected Result |
|-------|---------|-----------------|
| Compiler (Windows) | `cl` (in x64 Native Tools Command Prompt) | Shows compiler version |
| Compiler (Linux) | `g++ --version` or `clang++ --version` | GCC 11+ or Clang 14+ |
| CMake | `cmake --version` | Version 3.21+ |
| Git | `git --version` | Version 2.30+ |
| Project directory | `cd C:\dev\VizPsyche` or `cd ~/dev/VizPsyche` | Directory exists |
| Git initialized | `git status` | Shows "On branch main/master" |

This is a Linux terminal where every check passes:

![Terminal with the versions of g++, CMake and Git, and git status reporting a clean working tree](../images/01-versions.png)

Your versions will differ. They only have to be at least as new as the ones in the table.

---

## Common Issues

| Problem | Solution |
|---------|----------|
| `'cmake' is not recognized` | Restart terminal after CMake install, or add to PATH manually |
| `'git' is not recognized` | Restart terminal after Git install |
| `cl` shows error | Use **x64 Native Tools Command Prompt for VS 2022**, not regular Command Prompt |
| Permission denied | Run terminal as Administrator, or use a directory you own |

---

## Milestone

**Milestone: Environment Ready**

You should have:
- A C++20 compiler: Visual Studio 2022 with the C++ workload, GCC, or Clang
- CMake 3.21+ accessible from terminal
- Git 2.30+ accessible from terminal
- Empty `VizPsyche` project directory with Git initialized
- `.gitignore` committed

---

## What's Next

With the environment ready, we'll write our first graphics program in **Chapter 2**—a single-file "Hello Triangle" that gets pixels on screen as fast as possible.

> **Next:** [Chapter 2: Hello Triangle](02_HelloTriangle.md)

> **Previous:** [Introduction](00_Introduction.md)
