# AI Copilot • Hitbullseye & Code Copilot (3:4 Display)

A high-performance, stealth-enabled desktop assistant powered by **Google Gemini Flash** models (`gemini-3.5-flash-lite` / `gemini-3.5-flash` / `gemini-2.5-flash`) designed for competitive coding, fullstack development, and online assessment platforms like **Hitbullseye**, CAT, and aptitude tests.

> 📖 **About Page:** Read [ABOUT.md](ABOUT.md), view the static web page at [`docs/index.html`](docs/index.html), or click **`ℹ️ About`** inside the app footer (`Alt+A`).
> 🔗 **GitHub:** [https://github.com/PRUDHVI0143/ai_copilat](https://github.com/PRUDHVI0143/ai_copilat)

---

## 🚀 Key Features

### 🎯 Hitbullseye MCQ Search & Solve (`Alt+H` or `F2`)
- **Proctor-Safe Anti-Detection**:
  - **Zero Tab-Switch / Focus-Loss (`WS_EX_NOACTIVATE`)**: Never steals focus from your browser (`window.onblur` is not triggered).
  - **Screen-Capture Shield (`WDA_EXCLUDEFROMCAPTURE`)**: Excluded from screen recording and screen sharing APIs.
- **Instant Fullscreen Solve (`Alt+H`)**: Press **`Alt+H`** directly from the Hitbullseye test screen to capture and solve the active MCQ automatically.
- **Smart UI Filter**: Ignores question palettes (1 to 30), countdown timers, and navigation buttons; extracts solely the question and options.
- **High-Visibility Answers**: Formats answers with clear option letters (`🎯 ANSWER: (B)`) and crisp step-by-step logic.

### 🧹 Dedicated Clean Key (`Alt+X` / `F4` / `F9`)
- **Instant Reset**: Press **`Alt+X`**, **`F4`**, or **`F9`** (globally or in-app) to wipe clean:
  - Question text and screenshot preview
  - Solution text and timing metadata
  - Screenshot buffer and clipboard cache

### ⚡ Coding Modes & In-App About Page
- **DSA Mode (`Alt+8`)**: Competitive programming solver returning clean, optimal code (zero comments, zero TLE).
- **FullStack Mode (`Alt+9`)**: Bug diagnosis, framework fixes, and clean implementations.
- **One-Click Copy (`Alt+C`)**: Copies solution directly to clipboard.
- **In-App About Page (`ℹ️ About` / `Alt+A`)**: Displays app overview, GitHub link, stealth info, and hotkey cheat sheet directly inside the 3:4 overlay.

---

## ⌨️ Shortcut Keys Reference

| Shortcut | Action | Scope |
| :--- | :--- | :--- |
| **`Alt+H`** or **`F2`** | **🎯 MCQ Search & Solve (Auto-captures & solves active MCQ)** | **Global** |
| **`Alt+X`** or **`F4`** | **🧹 Clean All (Wipe Question & Solution)** | **Global** |
| **`Alt+8`** | **⚡ DSA Coding Solve** | **Global** |
| **`Alt+9`** | **🌐 FullStack Web Solve** | **Global** |
| **`Alt+S`** | **📸 Screen Snapshot to Preview** | **Global** |
| **`Alt+C`** | **📋 Copy Code / Solution** | **Global** |
| **`Alt+B`** | **➕ Add Screenshot to Multi-part Buffer** | **Global** |
| **`Alt+V`** | **📋 Sync Copied Question** | **Global** |
| **`Alt+D`** / **`F8`** / **`Alt+Q`** | **👁️ Toggle Show / Hide Overlay** | **Global** |
| **`Alt+O`** | **🔍 Cycle Opacity (100% → 88% → 72%)** | **Global** |
| **`Alt+T`** | **🛡️ Toggle Stealth Mode (Anti-Blur)** | **Global** |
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

3. **Launch Application**:
   - Double click **AI Copilot** on your Windows Desktop (create or recreate anytime with `add_desktop_shortcut.bat`).
   - Or double click `start_silent.vbs` / `start.bat` for completely silent launch with zero console window.
   - Or run from terminal:
     ```bash
     pythonw3.13 app.py --restart
     ```
