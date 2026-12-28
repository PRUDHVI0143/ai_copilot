# About AI Copilot • Hitbullseye & Code Assistant

**AI Copilot** is a Python assistant powered by **Google Gemini Flash** models, available as a **Terminal CLI (`cli.py`)** and a compact **3:4 Windows Desktop Overlay (`app.py`)** for solving online aptitude/assessment questions (such as **Hitbullseye**, CAT mock tests, and placement tests) as well as **DSA**, **FullStack**, and **SQL** coding problems.

- **Repository:** [https://github.com/PRUDHVI0143/ai_copilot](https://github.com/PRUDHVI0143/ai_copilot)

---

## 🎯 Key Capabilities

1. **Terminal CLI Mode (`cli.py` / `start_terminal.bat`)**
   - Runs directly inside PowerShell or Command Prompt with no browser or GUI window required.
   - Supports direct prompt arguments, multi-line paste (`/multi`), clipboard input (`/paste`), image files (`/img`), screen capture (`/snap`), mode switching (`/mode`), and copying solutions (`/copy`).
2. **Desktop Overlay Mode (`app.py`)**
   - Compact 3:4 Tkinter overlay with keyboard shortcuts (`Alt + H` / `F2` to solve, `Alt + X` / `F4` to clean, `Alt + 8` / `Alt + 9` for DSA / FullStack).
   - Built-in **About** page accessible via **`ℹ️ About`** (`Alt + A`).
3. **One-Key Clean (`Alt + X` / `F4` / `/clear`)**
   - Clears question text, previews, buffers, and solutions immediately.
4. **Silent Desktop Launcher**
   - Launches the desktop overlay via `pythonw3.13.exe` with single-instance mutex handling and an `AI Copilot` Desktop shortcut (`add_desktop_shortcut.bat`).

---

## 🧩 Architecture Overview

| File | Purpose |
| :--- | :--- |
| `cli.py` | Interactive and one-shot Terminal CLI interface (including `/lang` selector and `/ghost` typing) |
| `app.py` | 3:4 floating assistant window, language selector (`Alt+L`), minimize-to-tray integration, Ghost Typing (`Alt+G`), global hotkeys, clipboard monitor, quota tracker, and in-app About page |
| `ghost_typer.py` | Win32 low-level keyboard hook & `SendInput` character-by-character typer for coding & text answers |
| `tray_icon.py` | Native Win32 system tray icon, notification balloon, and right-click context menu |
| `ai_solver.py` | Google Gemini client (`GeminiSolver`) loading `.env` locally with automatic model-pool rotation (`gemini-3.5-flash-lite` → `gemini-3.5-flash` → `gemini-flash-latest` → `gemini-2.5-flash`) |
| `config.py` | System prompt definitions (`hitbullseye`, `mcq`, `dsa`, `fullstack`, `sql`, `text`) and model candidates |
| `screen_capture.py` | Full-screen capture, region capture, and multi-part vertical screenshot stitching |
| `start_terminal.bat` | Launches the interactive Terminal CLI (`cli.py`) |
| `start.bat` / `start_silent.vbs` / `start_tray.bat` | Console-free Windows launchers (floating window or direct `--tray` startup) targeting Python 3.13 |
| `add_desktop_shortcut.bat` | Creates the `AI Copilot` shortcut on the Windows Desktop with `copilot.ico` |

---

## 🔒 Privacy & Local Configuration

- Your Gemini API key is stored locally in `.env` (excluded from Git via `.gitignore`).
- Queries are sent directly from your local machine to the Google Gemini API—no third-party backend servers are involved.
