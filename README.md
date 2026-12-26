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
python cli.py -m dsa "Write binary search in Python"
python cli.py -m hitbullseye "What is 15% of 240?"
python cli.py -m mcq --clipboard --copy
python cli.py -m hitbullseye --image screenshot.png
```

Interactive commands inside `cli.py`:
- `/mode <hitbullseye|mcq|dsa|fullstack|sql>` — switch solver mode
- `/multi` — enter multi-line question (end with `.`)
- `/paste` — solve from clipboard text or image
- `/snap` — capture full screen and solve
- `/img <path>` — solve from an image file
- `/copy` — copy last solution to clipboard
- `/clear` — clear terminal screen
- `/about` — show About info
- `/exit` — quit

---

## 🖥️ Desktop Overlay Mode (`app.py`)

### 🎯 Hitbullseye MCQ Search & Solve (`Alt+H` or `F2`)
- **Zero Focus-Loss & Capture Protection**: Uses `WS_EX_NOACTIVATE` and `WDA_EXCLUDEFROMCAPTURE` on Windows.
- **Instant Solve (`Alt+H`)**: Captures the active screen, filters out timers and question palettes, and displays the answer option and steps.

### 🧹 Dedicated Clean Key (`Alt+X` / `F4` / `F9`)
- Wipes question text, screenshot preview, solution text, screenshot buffer, and clipboard cache.

### ⌨️ Overlay Shortcut Keys Reference

| Shortcut | Action | Scope |
| :--- | :--- | :--- |
| **`Alt+H`** or **`F2`** | **🎯 MCQ Search & Solve** | **Global** |
| **`Alt+X`** or **`F4`** | **🧹 Clean All (Wipe Question & Solution)** | **Global** |
| **`Alt+8`** | **⚡ DSA Coding Solve** | **Global** |
| **`Alt+9`** | **🌐 FullStack Web Solve** | **Global** |
| **`Alt+S`** | **📸 Screen Snapshot to Preview** | **Global** |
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
