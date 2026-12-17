# About AI Copilot • Hitbullseye & Code Assistant

**AI Copilot** is a lightweight, compact **3:4** Windows desktop overlay powered by **Google Gemini Flash** models, built for fast problem solving across online aptitude/assessment platforms (such as **Hitbullseye**, CAT mock tests, and campus placement assessments) as well as competitive programming (**DSA**) and **FullStack** development.

- **Repository:** [https://github.com/PRUDHVI0143/ai_copilat](https://github.com/PRUDHVI0143/ai_copilat)
- **Live Web About Page:** [`docs/index.html`](docs/index.html)

---

## 🎯 Design Goals

1. **Zero Workflow Interruption**
   - Uses Windows `WS_EX_NOACTIVATE` and `SW_SHOWNOACTIVATE` so waking, viewing, or triggering a capture never steals foreground focus from your browser or IDE (`window.onblur` is not triggered).
2. **Capture-Protected Overlay**
   - Applies Win32 `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)` so screen sharing and recording tools do not capture the overlay window.
3. **One-Key Screen Solve (`Alt + H`)**
   - Designed for platforms where copy/paste is disabled: captures the active screen silently, filters out timers, question palettes, and navigation chrome, and outputs the final option with concise reasoning.
4. **One-Key Instant Clean (`Alt + X` / `F4`)**
   - Clears the question text, preview image, screenshot buffer, clipboard tracking state, and solution panel in a single keystroke.
5. **Silent Desktop Launch**
   - Launches cleanly via `pythonw3.13.exe` with zero CMD console window, single-instance mutex protection, and a dedicated Windows Desktop shortcut (`AI Copilot`).

---

## 🧩 Architecture Overview

| File | Purpose |
| :--- | :--- |
| `app.py` | Main 3:4 Tkinter overlay UI, Win32 stealth flags, global hotkey listener (`keyboard` + `GetAsyncKeyState`), clipboard monitor, quota tracker, and in-app About page |
| `ai_solver.py` | Google Gemini client (`GeminiSolver`) loading `.env` locally with automatic model-pool rotation (`gemini-3.5-flash-lite` → `gemini-3.5-flash` → `gemini-flash-latest` → `gemini-2.5-flash`) |
| `config.py` | System prompt definitions (`hitbullseye`, `mcq`, `dsa`, `fullstack`, `sql`) and model candidates |
| `screen_capture.py` | Full-screen capture, region capture, and multi-part vertical screenshot stitching |
| `start.bat` / `start_silent.vbs` | Console-free Windows launchers targeting Python 3.13 |
| `add_desktop_shortcut.bat` | Creates the `AI Copilot` shortcut on the Windows Desktop with `copilot.ico` |

---

## 🔒 Privacy & Local Configuration

- Your Gemini API key is stored locally in `.env` (excluded from Git via `.gitignore`).
- Queries are sent directly from your local machine to the Google Gemini API—no third-party backend servers are involved.
