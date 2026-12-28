# AI Copilot • Hitbullseye & Code Copilot

A lightweight Python assistant powered by **Google Gemini Flash** models (`gemini-3.5-flash-lite` / `gemini-3.5-flash` / `gemini-2.5-flash`) with both a **Terminal CLI (`cli.py`)** and a **3:4 Desktop Overlay (`app.py`)** for competitive coding, fullstack development, SQL, and online MCQ assessments like **Hitbullseye**, CAT, and aptitude tests.

> 📖 **About Page:** Read [ABOUT.md](ABOUT.md) or click **`ℹ️ About`** inside the app footer (`Alt+A`) / run `python cli.py --about`.
> 🔗 **GitHub:** [https://github.com/PRUDHVI0143/ai_copilot](https://github.com/PRUDHVI0143/ai_copilot)

---

## 💻 Terminal Mode (`cli.py`)

Run directly in PowerShell or CMD without opening a browser or GUI window:

```bash
# Interactive terminal session
python cli.py
# or launch via start_terminal.bat

# One-shot question in terminal
python cli.py -m dsa -l java "Write binary search"
python cli.py -m dsa -l cpp "Two sum optimal"
python cli.py -m hitbullseye "What is 15% of 240?"
python cli.py -m mcq --clipboard --copy
python cli.py -m hitbullseye --image screenshot.png
```

Interactive commands inside `cli.py`:
- `/mode <hitbullseye|mcq|dsa|fullstack|sql|text>` — switch solver mode
- `/lang <auto|python|java|c|c++|javascript>` — select coding output language
- `/multi` — enter multi-line input (end with `.`)
- `/paste` — solve from clipboard text or image
- `/snap` — capture full screen and solve
- `/img <path>` — solve from an image file
- `/copy` — copy last solution to clipboard
- `/ghost` — arm Ghost Typing for last coding/text solution (`a-z`/`1-9` types output, `Esc` stops)
- `/clear` — clear terminal screen
- `/about` — show About info
- `/exit` — quit

---

## 🖥️ Floating Assistant & System Tray Mode (`app.py`)

- **System Tray Mode (`tray_icon.py`)**: Runs unobtrusively in the Windows notification area with a right-click menu (`Show/Hide`, `Minimize to Tray`, `Clean All`, `Open Terminal CLI`, `About`, `Exit`). Left-click the tray icon anytime to toggle the window.
- **Minimize to Tray**: Clicking the window minimize button (`_`), the **`🗕 Tray`** footer button, or pressing **`Alt+D` / `F8`** hides the window into the system tray while keeping background hotkeys active. Launch straight to tray via `start_tray.bat` (`pythonw3.13 app.py --tray`).
- **Floating Assistant Window**: Compact 3:4 always-on-top window—drag by the header bar, snap across corners via **`📌 Corner`**, cycle size presets (`📐 3:4`), or adjust transparency (`Alt+O`).
- **Ghost Typing (`Alt+G` — Coding & Text Only)**: When armed on a coding (`DSA`, `FullStack`, `SQL`) or `Text Q` solution, pressing any key `a–z` or `1–9` types the next character of the generated solution (`Esc` stops). Includes **`⚙️ Editor`** profiles (**`Smart IDE`** to prevent double tabs and extra auto-closed `}` braces, **`Indent Only`**, and **`Plain`**). Disabled for MCQ answers.
- **Instant Solve & Clean**: Press **`Alt+H` / `F2`** to solve or **`Alt+X` / `F4`** to wipe question text, preview image, buffer, and solution.

### ⌨️ Overlay Shortcut Keys Reference

| Shortcut | Action | Scope |
| :--- | :--- | :--- |
| **`Alt+H`** or **`F2`** | **🎯 MCQ Search & Solve** | **Global** |
| **`Alt+7`** / **`Alt+6`** | **📝 Text Question / 🗄️ SQL Solve** | **Global** |
| **`Alt+8`** | **⚡ DSA Coding Solve** | **Global** |
| **`Alt+9`** | **🌐 FullStack Web Solve** | **Global** |
| **`Alt+L`** | **💻 Cycle Output Language (`Auto` / `Python` / `Java` / `C` / `C++` / `JS`)** | **Global** |
| **`Alt+G`** | **👻 Toggle Ghost Typing (Coding & Text Only)** | **Global** |
| **`Alt+X`** or **`F4`** | **🧹 Clean All (Wipe Question & Solution)** | **Global** |
| **`Alt+S`** | **📸 Screen Snapshot to Preview (click `🔍 Solve Photo` to solve)** | **Global** |
| **`Alt+C`** | **📋 Copy Code / Solution** | **Global** |
| **`Alt+B`** | **➕ Add Screenshot to Multi-part Buffer** | **Global** |
| **`Alt+V`** | **📋 Sync Copied Question** | **Global** |
| **`Alt+D`** / **`F8`** / **`Alt+Q`** | **👁️ Toggle Show / Hide Overlay** | **Global** |
| **`Alt+O`** | **🔍 Cycle Opacity (100% → 88% → 72%)** | **Global** |
| **`Alt+T`** | **🛡️ Toggle Stealth Mode** | **Global** |
| **`Alt+A`** / **`ℹ️ About`** | **ℹ️ Open / Close In-App About Page** | **In-App** |

---

## 🛠️ Setup & Running

1. **Install Requirements**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Gemini API Key**:
   Copy `.env.example` to `.env` and add your free key from [Google AI Studio](https://aistudio.google.com/):
   ```env
   GEMINI_API_KEY=your_google_gemini_api_key_here
   ```

3. **Run in Terminal**:
   ```bash
   start_terminal.bat
   ```
   Or:
   ```bash
   python3.13 cli.py
   ```

4. **Run Desktop Overlay (optional)**:
   Double click **AI Copilot** on your Windows Desktop (create or recreate anytime with `add_desktop_shortcut.bat`), or run `start_silent.vbs` / `start.bat`.
