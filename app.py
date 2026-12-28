import os
import sys
import time
import ctypes
import subprocess
import webbrowser
from ctypes import wintypes
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk, ImageGrab

from ai_solver import GeminiSolver
from config import LANGUAGE_OPTIONS
from ghost_typer import GHOST_PROFILES, GhostTyper
from screen_capture import capture_full_screen, stitch_images_vertically
from tray_icon import WindowsTrayIcon

try:
    import keyboard
except ImportError:
    keyboard = None

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# 1. Immediately hide any attached console window (ensures no black CMD window ever shows)
try:
    console_hwnd = user32.GetConsoleWindow()
    if console_hwnd:
        user32.ShowWindow(console_hwnd, 0)  # SW_HIDE = 0
except Exception:
    pass

# 2. Set AppUserModelID so Windows Taskbar shows app name rather than "python app.py"
try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AICopilot.Hitbullseye.Overlay")
except Exception:
    pass

# Win32 Constants
VK_MENU = 0x12       # Alt
VK_CONTROL = 0x11    # Ctrl
VK_SHIFT = 0x10      # Shift

VK_D = 0x44          # D
VK_Q = 0x51          # Q
VK_H = 0x48          # H (MCQ Search & Solve)
VK_G = 0x47          # G (Ghost Typing Toggle)
VK_L = 0x4C          # L (Language Selector)
VK_M = 0x4D          # M
VK_X = 0x58          # X
VK_S = 0x53          # S
VK_C = 0x43          # C
VK_B = 0x42          # B
VK_V = 0x56          # V
VK_O = 0x4F          # O
VK_T = 0x54          # T
VK_6 = 0x36          # 6 (SQL)
VK_7 = 0x37          # 7 (Text Question)
VK_8 = 0x38          # 8
VK_9 = 0x39          # 9

VK_F2 = 0x71         # F2
VK_F4 = 0x73         # F4
VK_F8 = 0x77         # F8
VK_F9 = 0x78         # F9

WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
GWL_EXSTYLE = -20

SW_HIDE = 0
SW_NORMAL = 1
SW_SHOWNOACTIVATE = 4
SW_SHOW = 5
SW_RESTORE = 9

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

WDA_NONE = 0x00000000
WDA_MONITOR = 0x00000001
WDA_EXCLUDEFROMCAPTURE = 0x00000011

# Single Instance Mutex to prevent multiple conflicting instances
MUTEX_NAME = "AI_Code_Copilot_3x4_SingleInstance_Mutex"


class QueryChanceTracker:
    """Tracks rate limits and remaining chances (Gemini Flash free tier: 15 RPM)."""
    def __init__(self, max_rpm: int = 15):
        self.max_rpm = max_rpm
        self.query_timestamps = []
        self.total_queries_today = 0

    def record_query(self):
        now = time.time()
        self.query_timestamps.append(now)
        self.total_queries_today += 1

    def get_status(self) -> tuple[int, int, float, int]:
        """
        Returns: (remaining_chances, max_rpm, seconds_until_next_reset, total_today)
        """
        now = time.time()
        # Keep only queries from the past 60 seconds (RPM sliding window)
        self.query_timestamps = [t for t in self.query_timestamps if now - t < 60.0]
        used = len(self.query_timestamps)
        remaining = max(0, self.max_rpm - used)
        
        seconds_to_reset = 0.0
        if self.query_timestamps:
            oldest = self.query_timestamps[0]
            seconds_to_reset = max(0.0, 60.0 - (now - oldest))

        return remaining, self.max_rpm, seconds_to_reset, self.total_queries_today


class Modern3x4CodingAssistant:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("AI Copilot • Hitbullseye & Code (3:4)")
        try:
            ico_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "copilot.ico")
            if os.path.exists(ico_path):
                self.root.iconbitmap(ico_path)
        except Exception:
            pass

        # 3:4 Aspect Ratio Presets (Width : Height = 3 : 4 = 0.75)
        self.size_presets = [
            ("Standard 3:4", 420, 560),
            ("Compact 3:4", 390, 520),
            ("Large 3:4", 460, 613)
        ]
        self.current_preset_idx = 0
        self.win_width = self.size_presets[0][1]
        self.win_height = self.size_presets[0][2]
        self.corner_positions = ["Bottom-Left", "Bottom-Right", "Top-Right", "Top-Left"]
        self.current_corner_idx = 0
        self._drag_offset = (0, 0)

        self.apply_window_geometry()

        # Always-on-top overlay
        self.root.attributes("-topmost", True)

        # Hitbullseye Stealth & Proctoring Protections
        self.stealth_mode = True            # WS_EX_NOACTIVATE: Never steals focus from browser
        self.capture_protection = True      # WDA_EXCLUDEFROMCAPTURE: Invisible to screen shares
        self.opacity_levels = [1.0, 0.88, 0.72, 0.95]
        self.current_opacity_idx = 0

        # Visual Theme
        self.init_palette()

        # Application State
        self.solver = GeminiSolver()
        self.chance_tracker = QueryChanceTracker(max_rpm=15)
        self.screenshot_buffer = []
        self.current_preview_image = None
        self.thumb_photo = None
        self.is_visible = True
        self.about_visible = False
        self.auto_sync_clipboard = True
        self.last_copied_text = ""
        self.last_solution_copied = ""
        self.last_solve_category = None
        self.language_options = list(LANGUAGE_OPTIONS)
        self.current_lang_idx = 0
        self.selected_language = self.language_options[0]
        self.ghost_profiles = list(GHOST_PROFILES)
        self.current_ghost_profile_idx = 0
        self.selected_ghost_profile = self.ghost_profiles[0]
        self._tray_notified = False
        self.tray_icon = None
        self.ghost_typer = GhostTyper(
            on_progress=lambda idx, total: self.root.after(0, lambda i=idx, t=total: self._on_ghost_progress(i, t)),
            on_finish=lambda cancelled: self.root.after(0, lambda c=cancelled: self._on_ghost_finished(c)),
            ignored_hwnds_provider=self._get_own_hwnds,
        )

        # Build Interface
        self.create_widgets()

        # Minimize taskbar button -> System Tray
        self.root.bind("<Unmap>", self._on_window_unmap)

        # Start Windows System Tray Icon & Context Menu
        self._init_tray_icon()

        # Apply stealth window styles after window mapping
        self.root.after(100, self.apply_stealth_attributes)

        # Optional --tray / --minimized startup
        if "--tray" in sys.argv or "--minimized" in sys.argv:
            self.root.after(150, lambda: self.minimize_to_tray(notify=True))

        # In-App Key Bindings
        # Clean Key bindings
        self.root.bind("<Alt-Key-x>", lambda e: self.clean_all())
        self.root.bind("<Alt-Key-X>", lambda e: self.clean_all())
        self.root.bind("<F4>", lambda e: self.clean_all())
        self.root.bind("<F9>", lambda e: self.clean_all())
        self.root.bind("<Escape>", lambda e: self._on_escape_key())

        # Solve & Action bindings
        # MCQ Search & Solve (Alt+H primary, Alt+M / F2 aliases)
        self.root.bind("<Alt-Key-h>", lambda e: self.trigger_solve("hitbullseye"))
        self.root.bind("<Alt-Key-H>", lambda e: self.trigger_solve("hitbullseye"))
        self.root.bind("<Alt-Key-m>", lambda e: self.trigger_solve("hitbullseye"))
        self.root.bind("<Alt-Key-M>", lambda e: self.trigger_solve("hitbullseye"))
        self.root.bind("<F2>", lambda e: self.trigger_solve("hitbullseye"))
        self.root.bind("<Alt-Key-6>", lambda e: self.trigger_solve("sql"))
        self.root.bind("<Alt-Key-7>", lambda e: self.trigger_solve("text"))
        self.root.bind("<Alt-Key-8>", lambda e: self.trigger_solve("dsa"))
        self.root.bind("<Alt-Key-9>", lambda e: self.trigger_solve("fullstack"))
        self.root.bind("<Alt-Key-g>", lambda e: self.toggle_ghost_typing())
        self.root.bind("<Alt-Key-G>", lambda e: self.toggle_ghost_typing())
        self.root.bind("<Alt-Key-l>", lambda e: self.cycle_language())
        self.root.bind("<Alt-Key-L>", lambda e: self.cycle_language())
        self.root.bind("<Alt-Key-s>", lambda e: self.snap_screen_to_preview())
        self.root.bind("<Alt-Key-S>", lambda e: self.snap_screen_to_preview())
        self.root.bind("<Alt-Return>", lambda e: self.solve_captured_photo())
        self.root.bind("<Alt-Key-b>", lambda e: self.add_to_buffer())
        self.root.bind("<Alt-Key-B>", lambda e: self.add_to_buffer())
        self.root.bind("<Alt-Key-v>", lambda e: self.sync_clipboard_now())
        self.root.bind("<Alt-Key-V>", lambda e: self.sync_clipboard_now())
        self.root.bind("<Alt-Key-c>", lambda e: self.copy_code())
        self.root.bind("<Alt-Key-C>", lambda e: self.copy_code())
        self.root.bind("<Alt-Key-d>", lambda e: self.toggle_visibility())
        self.root.bind("<Alt-Key-D>", lambda e: self.toggle_visibility())
        self.root.bind("<Alt-Key-q>", lambda e: self.toggle_visibility())
        self.root.bind("<F8>", lambda e: self.toggle_visibility())
        self.root.bind("<Alt-Key-o>", lambda e: self.cycle_opacity())
        self.root.bind("<Alt-Key-O>", lambda e: self.cycle_opacity())
        self.root.bind("<Alt-Key-t>", lambda e: self.toggle_stealth_mode())
        self.root.bind("<Alt-Key-T>", lambda e: self.toggle_stealth_mode())
        self.root.bind("<Alt-Key-a>", lambda e: self.toggle_about_page())
        self.root.bind("<Alt-Key-A>", lambda e: self.toggle_about_page())

        # Start Global Hotkey Listener (Clean: Alt+X/F4, Bullseye: Alt+M/F2, Wake: Alt+D/F8)
        self.start_global_hotkey_listener()

        # Start Periodic Loops
        self.root.after(400, self.clipboard_monitor_loop)
        self.root.after(800, self.chance_meter_loop)

        # Handle Clean Shutdown
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def init_palette(self):
        """Ultra-modern Obsidian & Cyber-Slate visual palette."""
        self.c_bg = "#090d16"           # Canvas
        self.c_card = "#131926"         # Card Surface
        self.c_card_border = "#222c42"  # Outer Border
        self.c_inner = "#0c101a"        # High-contrast Editor
        self.c_inner_border = "#1e2638"
        
        # Action Accents
        self.c_accent_bullseye = "#7c3aed" # Royal Violet (Hitbullseye)
        self.c_accent_dsa = "#2563eb"      # Royal Blue
        self.c_accent_fs = "#4f46e5"       # Electric Indigo
        self.c_accent_snap = "#0284c7"     # Sky Blue
        self.c_emerald = "#059669"         # Emerald Green
        self.c_amber = "#d97706"           # Warm Amber
        self.c_rose = "#dc2626"            # Crimson Alert
        self.c_clean = "#be123c"           # Clean Key Distinctive Rose

        # Typography
        self.c_text_bright = "#f8fafc"
        self.c_text_main = "#e2e8f0"
        self.c_text_dim = "#94a3b8"
        self.c_text_code = "#4ade80"       # Terminal Green
        self.c_gold = "#facc15"            # Answer Gold

        self.root.configure(bg=self.c_bg)

    def apply_window_geometry(self):
        """Places 3:4 floating window at the selected screen corner."""
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        corner = self.corner_positions[self.current_corner_idx]
        margin_x = 18
        margin_top = 18
        margin_bottom = 58

        if corner == "Bottom-Left":
            pos_x = margin_x
            pos_y = max(margin_top, screen_h - self.win_height - margin_bottom)
        elif corner == "Bottom-Right":
            pos_x = max(margin_x, screen_w - self.win_width - margin_x)
            pos_y = max(margin_top, screen_h - self.win_height - margin_bottom)
        elif corner == "Top-Right":
            pos_x = max(margin_x, screen_w - self.win_width - margin_x)
            pos_y = margin_top
        else:  # Top-Left
            pos_x = margin_x
            pos_y = margin_top

        self.root.geometry(f"{self.win_width}x{self.win_height}+{pos_x}+{pos_y}")

    def cycle_corner_position(self):
        """Moves the floating window across screen corners."""
        self.current_corner_idx = (self.current_corner_idx + 1) % len(self.corner_positions)
        corner = self.corner_positions[self.current_corner_idx]
        self.apply_window_geometry()
        self.set_process(f"Floating window snapped to {corner}", state="ready")

    def _start_drag(self, event):
        self._drag_offset = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())

    def _on_drag(self, event):
        x = event.x_root - self._drag_offset[0]
        y = event.y_root - self._drag_offset[1]
        self.root.geometry(f"+{x}+{y}")

    def apply_stealth_attributes(self):
        """
        Applies anti-focus-loss and screen-capture exclusion styles.
        This prevents Hitbullseye from detecting tab switches or window blurs!
        """
        try:
            hwnd = self.root.winfo_id()
            parent = user32.GetParent(hwnd) or hwnd

            # 1. Screen Capture / Screen-Sharing Exclusion (Hitbullseye proctoring protection)
            if self.capture_protection:
                try:
                    res = user32.SetWindowDisplayAffinity(parent, WDA_EXCLUDEFROMCAPTURE)
                    if not res:
                        user32.SetWindowDisplayAffinity(parent, WDA_MONITOR)
                except Exception:
                    pass

            # 2. Non-Activating Window Style (Zero focus loss / tab-switch detection)
            if self.stealth_mode:
                style = user32.GetWindowLongW(parent, GWL_EXSTYLE)
                user32.SetWindowLongW(parent, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOPMOST)

            # Ensure window is visible even if parent launcher used SW_HIDE
            if self.is_visible:
                user32.ShowWindow(parent, SW_SHOWNOACTIVATE)
                user32.SetWindowPos(parent, -1, 0, 0, 0, 0, SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
        except Exception as e:
            print(f"[Notice] Stealth setup: {e}")

    def cycle_display_size(self):
        """Cycles through 3:4 aspect ratio presets."""
        self.current_preset_idx = (self.current_preset_idx + 1) % len(self.size_presets)
        preset_name, w, h = self.size_presets[self.current_preset_idx]
        self.win_width = w
        self.win_height = h
        self.apply_window_geometry()
        self.btn_size.config(text=f"📐 3:4 ({w}x{h})")
        self.set_process(f"Resized display to {preset_name} ({w}x{h})", state="ready")

    def cycle_opacity(self):
        """Cycles window transparency for subtle overlaying (Alt+O)."""
        self.current_opacity_idx = (self.current_opacity_idx + 1) % len(self.opacity_levels)
        opacity = self.opacity_levels[self.current_opacity_idx]
        self.root.attributes("-alpha", opacity)
        percent = int(opacity * 100)
        self.btn_opacity.config(text=f"👁️ {percent}%")
        self.set_process(f"Opacity set to {percent}% [Alt+O]", state="ready")

    def cycle_language(self):
        """Cycles coding output language (Auto, Python, Java, C, C++, JavaScript)."""
        self.current_lang_idx = (self.current_lang_idx + 1) % len(self.language_options)
        self.selected_language = self.language_options[self.current_lang_idx]
        short_label = "JS" if self.selected_language == "JavaScript" else self.selected_language
        fg_color = "#4ade80" if self.selected_language == "Auto" else "#facc15"
        self.btn_lang.config(text=f"💻 Lang: {short_label} [Alt+L]", fg=fg_color)
        self.set_process(f"Output language set to {self.selected_language} [Alt+L]", state="ready")

    def toggle_stealth_mode(self):
        """Toggles zero-focus-loss stealth mode."""
        self.stealth_mode = not self.stealth_mode
        self.apply_stealth_attributes()
        if self.stealth_mode:
            self.badge_stealth.config(text="🛡️ Stealth: ON", bg="#14532d", fg="#4ade80")
            self.set_process("Stealth Mode ON • Zero Tab-Switch Detection", state="ready")
        else:
            self.badge_stealth.config(text="🛡️ Stealth: OFF", bg="#374151", fg="#9ca3af")
            self.set_process("Stealth Mode OFF • Standard window focus", state="ready")

    def create_btn(self, parent, text, command, bg, fg="#ffffff", hover_bg=None, font=("Segoe UI", 8, "bold"), padx=4, pady=4):
        """Creates modern rounded flat buttons with hover feedback."""
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=hover_bg or bg,
            activeforeground="#ffffff",
            relief=tk.FLAT,
            bd=0,
            cursor="hand2",
            font=font,
            padx=padx,
            pady=pady
        )
        if hover_bg:
            btn.bind("<Enter>", lambda e: btn.config(bg=hover_bg))
            btn.bind("<Leave>", lambda e: btn.config(bg=bg))
        return btn

    def create_widgets(self):
        # =======================================================
        # 1. TOP HEADER WITH STATUS, STEALTH & CLEAN KEY BADGE
        # =======================================================
        top_bar = tk.Frame(self.root, bg=self.c_bg, padx=8, pady=4, cursor="fleur")
        top_bar.pack(fill=tk.X)
        top_bar.bind("<Button-1>", self._start_drag)
        top_bar.bind("<B1-Motion>", self._on_drag)

        # Left: App Brand & Status
        brand_frame = tk.Frame(top_bar, bg=self.c_bg)
        brand_frame.pack(side=tk.LEFT)

        self.status_dot = tk.Label(brand_frame, text="●", font=("Segoe UI", 9, "bold"), bg=self.c_bg, fg=self.c_emerald)
        self.status_dot.pack(side=tk.LEFT, padx=(0, 4))

        tk.Label(brand_frame, text="AI COPILOT", font=("Segoe UI", 9, "bold"), bg=self.c_bg, fg=self.c_text_bright).pack(side=tk.LEFT)
        
        self.ratio_badge = tk.Label(brand_frame, text="3:4", font=("Segoe UI", 7, "bold"), bg="#1e293b", fg="#38bdf8", padx=4, pady=1)
        self.ratio_badge.pack(side=tk.LEFT, padx=(4, 4))

        # Stealth Mode Pill (Anti-Tab-Switch Detector Protection)
        self.badge_stealth = tk.Label(
            brand_frame, 
            text="🛡️ Stealth: ON", 
            font=("Segoe UI", 7, "bold"), 
            bg="#14532d", 
            fg="#4ade80", 
            padx=5, 
            pady=1,
            cursor="hand2"
        )
        self.badge_stealth.pack(side=tk.LEFT, padx=(2, 0))
        self.badge_stealth.bind("<Button-1>", lambda e: self.toggle_stealth_mode())

        # Right: Key Badges & Limited Chance Meter
        right_header = tk.Frame(top_bar, bg=self.c_bg)
        right_header.pack(side=tk.RIGHT)

        # CLEAN KEY PROMINENT BADGE (User Request)
        self.badge_clean = tk.Label(
            right_header, 
            text="Clean: Alt+X / F4", 
            font=("Segoe UI", 7, "bold"), 
            bg="#4c0519", 
            fg="#fda4af", 
            padx=5, 
            pady=1,
            cursor="hand2"
        )
        self.badge_clean.pack(side=tk.RIGHT, padx=(4, 0))
        self.badge_clean.bind("<Button-1>", lambda e: self.clean_all())

        # Hotkey Wake badge
        self.wake_badge = tk.Label(
            right_header, 
            text="Wake: Alt+D / F8", 
            font=("Segoe UI", 7, "bold"), 
            bg="#1e293b", 
            fg="#cbd5e1", 
            padx=5, 
            pady=1,
            cursor="hand2"
        )
        self.wake_badge.pack(side=tk.RIGHT, padx=(4, 0))
        self.wake_badge.bind("<Button-1>", lambda e: self.toggle_visibility())

        # LIMITED CHANCE BADGE (Tracks 15 RPM Free Tier Quota)
        self.chance_badge = tk.Label(
            right_header, 
            text="⚡ 15/15", 
            font=("Segoe UI", 8, "bold"), 
            bg="#14532d", 
            fg="#4ade80", 
            padx=5, 
            pady=1
        )
        self.chance_badge.pack(side=tk.RIGHT)

        # Sub-status text
        sub_status_bar = tk.Frame(self.root, bg=self.c_bg, padx=8, pady=1)
        sub_status_bar.pack(fill=tk.X)

        self.process_lbl = tk.Label(
            sub_status_bar, 
            text="Ready • Hitbullseye MCQ Search & Solve Active [Alt+H]", 
            font=("Segoe UI", 8), 
            bg=self.c_bg, 
            fg=self.c_text_dim
        )
        self.process_lbl.pack(side=tk.LEFT)

        self.buffer_badge = tk.Label(sub_status_bar, text="", font=("Segoe UI", 8, "bold"), bg=self.c_bg, fg="#fde047")
        self.buffer_badge.pack(side=tk.RIGHT)

        # =======================================================
        # 2. FORMATTED COMMAND BUTTON GRID (Order & Clean Format)
        # =======================================================
        cmd_card = tk.Frame(
            self.root, 
            bg=self.c_card, 
            highlightbackground=self.c_card_border, 
            highlightthickness=1, 
            bd=0, 
            padx=6, 
            pady=5
        )
        cmd_card.pack(fill=tk.X, padx=8, pady=(2, 4))

        # Configure 4-column balanced grid
        for i in range(4):
            cmd_card.grid_columnconfigure(i, weight=1, uniform="btn_col")

        # --- ROW 1: AI SOLVE ACTIONS ---
        # 1. HITBULLSEYE / MCQ SEARCH & SOLVER (Alt+H primary)
        btn_bullseye = self.create_btn(
            cmd_card, 
            "🎯 MCQ Solve\n[Alt+H / F2]", 
            lambda: self.trigger_solve("hitbullseye"), 
            bg=self.c_accent_bullseye, 
            hover_bg="#9333ea", 
            pady=3
        )
        btn_bullseye.grid(row=0, column=0, sticky="ew", padx=2, pady=2)

        # 2. DSA / COMPETITIVE CODING (Alt+8)
        btn_dsa = self.create_btn(
            cmd_card, 
            "⚡ DSA\n[Alt+8]", 
            lambda: self.trigger_solve("dsa"), 
            bg=self.c_accent_dsa, 
            hover_bg="#3b82f6", 
            pady=3
        )
        btn_dsa.grid(row=0, column=1, sticky="ew", padx=2, pady=2)

        # 3. FULLSTACK / DEV (Alt+9)
        btn_fs = self.create_btn(
            cmd_card, 
            "🌐 FullStack\n[Alt+9]", 
            lambda: self.trigger_solve("fullstack"), 
            bg=self.c_accent_fs, 
            hover_bg="#6366f1", 
            pady=3
        )
        btn_fs.grid(row=0, column=2, sticky="ew", padx=2, pady=2)

        # 4. INSTANT SCREEN SNAP (Alt+S)
        btn_snap = self.create_btn(
            cmd_card, 
            "📸 Screen\n[Alt+S]", 
            self.snap_screen_to_preview, 
            bg=self.c_accent_snap, 
            hover_bg="#38bdf8", 
            pady=3
        )
        btn_snap.grid(row=0, column=3, sticky="ew", padx=2, pady=2)

        # --- ROW 2: WORKFLOW, COPY & CLEAN KEY ---
        btn_sync = self.create_btn(
            cmd_card, 
            "📋 Sync Copied\n[Alt+V]", 
            self.sync_clipboard_now, 
            bg="#1e293b", 
            hover_bg="#334155", 
            font=("Segoe UI", 7, "bold"), 
            pady=3
        )
        btn_sync.grid(row=1, column=0, sticky="ew", padx=2, pady=2)

        btn_buf = self.create_btn(
            cmd_card, 
            "➕ Add SS\n[Alt+B]", 
            self.add_to_buffer, 
            bg="#273248", 
            hover_bg="#354360", 
            font=("Segoe UI", 7, "bold"), 
            pady=3
        )
        btn_buf.grid(row=1, column=1, sticky="ew", padx=2, pady=2)

        self.btn_copy_code = self.create_btn(
            cmd_card, 
            "📋 Copy Code\n[Alt+C]", 
            self.copy_code, 
            bg=self.c_emerald, 
            hover_bg="#10b981", 
            font=("Segoe UI", 7, "bold"), 
            pady=3
        )
        self.btn_copy_code.grid(row=1, column=2, sticky="ew", padx=2, pady=2)

        # CLEAN ALL KEY BUTTON (User Request)
        self.btn_clr_all = self.create_btn(
            cmd_card, 
            "🧹 Clean All\n[Alt+X / F4]", 
            self.clean_all, 
            bg=self.c_clean, 
            fg="#ffe4e6", 
            hover_bg="#e11d48", 
            font=("Segoe UI", 7, "bold"), 
            pady=3
        )
        self.btn_clr_all.grid(row=1, column=3, sticky="ew", padx=2, pady=2)

        # --- ROW 3: TEXT / SQL & GHOST TYPING (Coding & Text Only) ---
        btn_text_q = self.create_btn(
            cmd_card,
            "📝 Text Q\n[Alt+7]",
            lambda: self.trigger_solve("text"),
            bg="#0f766e",
            hover_bg="#14b8a6",
            font=("Segoe UI", 7, "bold"),
            pady=2,
        )
        btn_text_q.grid(row=2, column=0, sticky="ew", padx=2, pady=(2, 1))

        btn_sql = self.create_btn(
            cmd_card,
            "🗄️ SQL\n[Alt+6]",
            lambda: self.trigger_solve("sql"),
            bg="#1d4ed8",
            hover_bg="#3b82f6",
            font=("Segoe UI", 7, "bold"),
            pady=2,
        )
        btn_sql.grid(row=2, column=1, sticky="ew", padx=2, pady=(2, 1))

        self.btn_ghost = self.create_btn(
            cmd_card,
            "👻 Ghost: OFF\n[Alt+G]",
            self.toggle_ghost_typing,
            bg="#312e81",
            fg="#c7d2fe",
            hover_bg=None,
            font=("Segoe UI", 7, "bold"),
            pady=2,
        )
        self.btn_ghost.grid(row=2, column=2, sticky="ew", padx=2, pady=(2, 1))

        self.btn_ghost_profile = self.create_btn(
            cmd_card,
            "⚙️ Editor:\nSmart IDE",
            self.cycle_ghost_profile,
            bg="#1e293b",
            fg="#38bdf8",
            hover_bg="#334155",
            font=("Segoe UI", 7, "bold"),
            pady=2,
        )
        self.btn_ghost_profile.grid(row=2, column=3, sticky="ew", padx=2, pady=(2, 1))

        # =======================================================
        # 3. CONTENT AREA (Solver Paned Split & About Page)
        # =======================================================
        self.content_area = tk.Frame(self.root, bg=self.c_bg)
        self.content_area.pack(fill=tk.BOTH, expand=True, padx=8, pady=2)

        self.paned = tk.PanedWindow(
            self.content_area, 
            orient=tk.VERTICAL, 
            bg=self.c_bg, 
            sashwidth=4, 
            sashrelief=tk.FLAT, 
            bd=0
        )
        self.paned.pack(fill=tk.BOTH, expand=True)

        # Build Inline About Page (hidden until toggled)
        self.create_about_page()

        # -------------------------------------------------------
        # TOP CARD: QUESTION PREVIEW PANE
        # -------------------------------------------------------
        self.q_card = tk.Frame(
            self.paned, 
            bg=self.c_card, 
            highlightbackground=self.c_card_border, 
            highlightthickness=1, 
            bd=0
        )
        self.paned.add(self.q_card, minsize=120, height=180)

        # Question Header Toolbar
        q_header = tk.Frame(self.q_card, bg=self.c_card, padx=6, pady=3)
        q_header.pack(fill=tk.X)

        q_title_box = tk.Frame(q_header, bg=self.c_card)
        q_title_box.pack(side=tk.LEFT)

        tk.Label(q_title_box, text="📌 QUESTION PREVIEW", font=("Segoe UI", 8, "bold"), bg=self.c_card, fg="#93c5fd").pack(side=tk.LEFT)
        
        self.q_source_pill = tk.Label(q_title_box, text="[Press Alt+H to Search & Solve Screen]", font=("Segoe UI", 7), bg="#1e293b", fg=self.c_text_dim, padx=4, pady=1)
        self.q_source_pill.pack(side=tk.LEFT, padx=(5, 0))

        # Question Action tools
        q_tools = tk.Frame(q_header, bg=self.c_card)
        q_tools.pack(side=tk.RIGHT)

        self.btn_autosync = self.create_btn(q_tools, "⚡ Auto-Sync: ON", self.toggle_autosync, bg="#162238", fg="#38bdf8", hover_bg="#213354", font=("Segoe UI", 7, "bold"), padx=4, pady=1)
        self.btn_autosync.pack(side=tk.LEFT, padx=1)

        btn_clr_q = self.create_btn(q_tools, "🧹 Clean Q", self.clear_question, bg="#273248", hover_bg="#354360", font=("Segoe UI", 7), padx=4, pady=1)
        btn_clr_q.pack(side=tk.LEFT, padx=(1, 0))

        # Question Body
        q_body = tk.Frame(self.q_card, bg=self.c_card, padx=6, pady=3)
        q_body.pack(fill=tk.BOTH, expand=True)

        # Question Text Area
        q_text_frame = tk.Frame(q_body, bg=self.c_inner, highlightbackground=self.c_inner_border, highlightthickness=1)
        q_text_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.q_text = tk.Text(
            q_text_frame,
            bg=self.c_inner,
            fg=self.c_text_main,
            insertbackground="#38bdf8",
            font=("Consolas", 9),
            wrap=tk.WORD,
            relief=tk.FLAT,
            padx=6,
            pady=4,
            bd=0
        )
        q_scroll_y = ttk.Scrollbar(q_text_frame, orient=tk.VERTICAL, command=self.q_text.yview)
        self.q_text.configure(yscrollcommand=q_scroll_y.set)
        q_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.q_text.pack(fill=tk.BOTH, expand=True)
        self.q_text.bind("<KeyRelease>", self.on_question_text_changed)

        # Screenshot Thumbnail Box + Search & Solve Photo Button
        self.thumb_box = tk.Frame(q_body, bg=self.c_inner, width=114, highlightbackground=self.c_inner_border, highlightthickness=1)
        self.thumb_box.pack(side=tk.RIGHT, fill=tk.Y, padx=(4, 0))
        self.thumb_box.pack_propagate(False)

        self.btn_solve_photo = self.create_btn(
            self.thumb_box,
            "🔍 Search & Solve",
            self.solve_captured_photo,
            bg="#7c3aed",
            fg="#ffffff",
            hover_bg=None,
            font=("Segoe UI", 7, "bold"),
            padx=3,
            pady=3,
        )
        self.btn_solve_photo.pack(side=tk.BOTTOM, fill=tk.X, padx=3, pady=(2, 3))

        self.thumb_lbl = tk.Label(
            self.thumb_box, 
            text="No Photo\n[Alt+S]", 
            font=("Segoe UI", 7), 
            bg=self.c_inner, 
            fg=self.c_text_dim,
            justify=tk.CENTER
        )
        self.thumb_lbl.pack(fill=tk.BOTH, expand=True)

        # -------------------------------------------------------
        # BOTTOM CARD: ANSWER / SOLUTION PANE
        # -------------------------------------------------------
        self.a_card = tk.Frame(
            self.paned, 
            bg=self.c_card, 
            highlightbackground=self.c_card_border, 
            highlightthickness=1, 
            bd=0
        )
        self.paned.add(self.a_card, minsize=160)

        # Answer Header
        a_header = tk.Frame(self.a_card, bg=self.c_card, padx=6, pady=3)
        a_header.pack(fill=tk.X)

        a_title_box = tk.Frame(a_header, bg=self.c_card)
        a_title_box.pack(side=tk.LEFT)

        tk.Label(a_title_box, text="💡 SOLUTION", font=("Segoe UI", 8, "bold"), bg=self.c_card, fg="#86efac").pack(side=tk.LEFT)
        
        self.btn_lang = self.create_btn(
            a_title_box,
            "💻 Lang: Auto [Alt+L]",
            self.cycle_language,
            bg="#1e293b",
            fg="#4ade80",
            hover_bg="#334155",
            font=("Segoe UI", 7, "bold"),
            padx=5,
            pady=1,
        )
        self.btn_lang.pack(side=tk.LEFT, padx=(5, 0))

        # Timing / Model Meta
        self.a_meta_lbl = tk.Label(a_header, text="", font=("Segoe UI", 8), bg=self.c_card, fg=self.c_text_dim)
        self.a_meta_lbl.pack(side=tk.RIGHT, padx=4)

        btn_clr_ans = self.create_btn(a_header, "🧹 Clean Ans", self.clear_answer, bg="#273248", hover_bg="#354360", font=("Segoe UI", 7), padx=4, pady=1)
        btn_clr_ans.pack(side=tk.RIGHT)

        # Answer Code / Text Editor
        a_body = tk.Frame(self.a_card, bg=self.c_card, padx=6, pady=3)
        a_body.pack(fill=tk.BOTH, expand=True)

        a_text_frame = tk.Frame(a_body, bg=self.c_inner, highlightbackground=self.c_inner_border, highlightthickness=1)
        a_text_frame.pack(fill=tk.BOTH, expand=True)

        self.a_text = tk.Text(
            a_text_frame,
            bg=self.c_inner,
            fg=self.c_text_code,
            insertbackground=self.c_text_code,
            font=("Consolas", 10),
            wrap=tk.WORD,
            relief=tk.FLAT,
            padx=7,
            pady=5,
            bd=0
        )
        a_scroll_y = ttk.Scrollbar(a_text_frame, orient=tk.VERTICAL, command=self.a_text.yview)
        a_scroll_x = ttk.Scrollbar(a_text_frame, orient=tk.HORIZONTAL, command=self.a_text.xview)
        self.a_text.configure(xscrollcommand=a_scroll_x.set, yscrollcommand=a_scroll_y.set)

        a_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        a_scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        self.a_text.pack(fill=tk.BOTH, expand=True)

        # Tag configuration for syntax highlights in solution
        self.a_text.tag_configure("ans_gold", foreground="#facc15", font=("Consolas", 11, "bold"))
        self.a_text.tag_configure("sub_head", foreground="#38bdf8", font=("Consolas", 9, "bold"))
        self.a_text.tag_configure("step_txt", foreground="#e2e8f0", font=("Consolas", 9))
        self.a_text.tag_configure("ghost_done", foreground="#38bdf8", background="#172554")

        # =======================================================
        # 4. FOOTER TOOLBAR
        # =======================================================
        footer = tk.Frame(self.root, bg=self.c_bg, padx=8, pady=3)
        footer.pack(fill=tk.X, side=tk.BOTTOM)

        self.footer_model_lbl = tk.Label(footer, text="Model: Gemini 3.5 Flash Lite • Hitbullseye Ready", font=("Segoe UI", 7), bg=self.c_bg, fg=self.c_text_dim)
        self.footer_model_lbl.pack(side=tk.LEFT)

        preset_name, w, h = self.size_presets[self.current_preset_idx]
        self.btn_size = self.create_btn(
            footer, 
            f"📐 3:4 ({w}x{h})", 
            self.cycle_display_size, 
            bg="#1e2433", 
            fg=self.c_text_dim, 
            hover_bg="#2c344a",
            font=("Segoe UI", 7),
            padx=4, 
            pady=1
        )
        self.btn_size.pack(side=tk.RIGHT, padx=(3, 0))

        # Opacity Toggle Button (Alt+O)
        self.btn_opacity = self.create_btn(
            footer, 
            "👁️ 100% [Alt+O]", 
            self.cycle_opacity, 
            bg="#1e2433", 
            fg=self.c_text_dim, 
            hover_bg="#2c344a",
            font=("Segoe UI", 7),
            padx=4, 
            pady=1
        )
        self.btn_opacity.pack(side=tk.RIGHT, padx=(3, 0))

        # Minimize to Tray Button
        self.btn_tray = self.create_btn(
            footer,
            "🗕 Tray",
            lambda: self.minimize_to_tray(notify=True),
            bg="#1e2433",
            fg="#cbd5e1",
            hover_bg="#2c344a",
            font=("Segoe UI", 7, "bold"),
            padx=4,
            pady=1
        )
        self.btn_tray.pack(side=tk.RIGHT, padx=(3, 0))

        # Floating Corner Snap Button
        self.btn_float = self.create_btn(
            footer,
            "📌 Corner",
            self.cycle_corner_position,
            bg="#1e2433",
            fg=self.c_text_dim,
            hover_bg="#2c344a",
            font=("Segoe UI", 7),
            padx=4,
            pady=1
        )
        self.btn_float.pack(side=tk.RIGHT, padx=(3, 0))

        # About Page Toggle Button (Alt+A)
        self.btn_about = self.create_btn(
            footer,
            "ℹ️ About",
            self.toggle_about_page,
            bg="#1e2433",
            fg="#93c5fd",
            hover_bg="#2c344a",
            font=("Segoe UI", 7, "bold"),
            padx=5,
            pady=1
        )
        self.btn_about.pack(side=tk.RIGHT)

    def create_about_page(self):
        """Builds the inline stealth-safe About Page inside the 3:4 overlay."""
        self.about_card = tk.Frame(
            self.content_area,
            bg=self.c_card,
            highlightbackground=self.c_card_border,
            highlightthickness=1,
            bd=0
        )

        about_header = tk.Frame(self.about_card, bg=self.c_card, padx=8, pady=5)
        about_header.pack(fill=tk.X)

        tk.Label(
            about_header,
            text="ℹ️ ABOUT AI COPILOT",
            font=("Segoe UI", 9, "bold"),
            bg=self.c_card,
            fg="#93c5fd"
        ).pack(side=tk.LEFT)

        btn_back = self.create_btn(
            about_header,
            "← Back to Solver",
            self.toggle_about_page,
            bg=self.c_accent_dsa,
            hover_bg="#3b82f6",
            font=("Segoe UI", 7, "bold"),
            padx=6,
            pady=2
        )
        btn_back.pack(side=tk.RIGHT)

        btn_gh = self.create_btn(
            about_header,
            "🌐 GitHub",
            lambda: webbrowser.open("https://github.com/PRUDHVI0143/ai_copilot"),
            bg="#1e293b",
            fg="#4ade80",
            hover_bg="#334155",
            font=("Segoe UI", 7, "bold"),
            padx=6,
            pady=2
        )
        btn_gh.pack(side=tk.RIGHT, padx=(0, 4))

        about_body = tk.Frame(self.about_card, bg=self.c_card, padx=6, pady=4)
        about_body.pack(fill=tk.BOTH, expand=True)

        text_wrap = tk.Frame(
            about_body,
            bg=self.c_inner,
            highlightbackground=self.c_inner_border,
            highlightthickness=1
        )
        text_wrap.pack(fill=tk.BOTH, expand=True)

        about_text = tk.Text(
            text_wrap,
            bg=self.c_inner,
            fg=self.c_text_main,
            font=("Segoe UI", 9),
            wrap=tk.WORD,
            relief=tk.FLAT,
            padx=10,
            pady=8,
            bd=0,
            cursor="arrow"
        )
        about_scroll = ttk.Scrollbar(text_wrap, orient=tk.VERTICAL, command=about_text.yview)
        about_text.configure(yscrollcommand=about_scroll.set)
        about_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        about_text.pack(fill=tk.BOTH, expand=True)

        about_text.tag_configure("h1", foreground="#f8fafc", font=("Segoe UI", 11, "bold"))
        about_text.tag_configure("h2", foreground="#38bdf8", font=("Segoe UI", 9, "bold"))
        about_text.tag_configure("hi", foreground="#4ade80", font=("Segoe UI", 9, "bold"))
        about_text.tag_configure("key", foreground="#facc15", font=("Consolas", 8, "bold"))
        about_text.tag_configure("dim", foreground="#94a3b8", font=("Segoe UI", 8))
        about_text.tag_configure("link", foreground="#60a5fa", font=("Segoe UI", 8, "underline"))
        about_text.tag_bind("link", "<Button-1>", lambda e: webbrowser.open("https://github.com/PRUDHVI0143/ai_copilot"))
        about_text.tag_bind("link", "<Enter>", lambda e: about_text.config(cursor="hand2"))
        about_text.tag_bind("link", "<Leave>", lambda e: about_text.config(cursor="arrow"))

        about_text.insert(tk.END, "AI Copilot • Hitbullseye & Code\n", "h1")
        about_text.insert(tk.END, "Version 2.0 • Compact 3:4 Stealth Overlay\n\n", "dim")

        about_text.insert(tk.END, "Repository:\n", "h2")
        about_text.insert(tk.END, "https://github.com/PRUDHVI0143/ai_copilot\n\n", "link")

        about_text.insert(tk.END, "Core Features\n", "h2")
        about_text.insert(tk.END, "• Hitbullseye & MCQ Solver: ", "hi")
        about_text.insert(tk.END, "Auto-captures screen, ignores timers/palettes, and outputs clear option answers & steps.\n")
        about_text.insert(tk.END, "• Proctor-Safe Stealth: ", "hi")
        about_text.insert(tk.END, "Uses WS_EX_NOACTIVATE (zero tab-switch/focus loss) and WDA_EXCLUDEFROMCAPTURE (screen-share shield).\n")
        about_text.insert(tk.END, "• Instant Clean Key: ", "hi")
        about_text.insert(tk.END, "Clears question, preview image, buffer, and answer in one press.\n")
        about_text.insert(tk.END, "• DSA & FullStack Coding: ", "hi")
        about_text.insert(tk.END, "Produces pure, zero-comment executable code.\n\n")

        about_text.insert(tk.END, "Global Hotkeys\n", "h2")
        shortcuts = [
            ("Alt+H / F2", "MCQ Search & Solve (Hitbullseye)"),
            ("Alt+7 / Alt+6", "Text Question / SQL Solve"),
            ("Alt+8 / Alt+9", "DSA / FullStack Code Solve"),
            ("Alt+L", "Cycle Output Lang (Auto/Py/Java/C/C++/JS)"),
            ("Alt+G", "Toggle Ghost Typing (Code & Text)"),
            ("Alt+X / F4", "Clean All (Reset Q & A)"),
            ("Alt+S / Alt+B", "Screen Snap / Add to Buffer"),
            ("Alt+C / Alt+V", "Copy Solution / Sync Clipboard"),
            ("Alt+D / F8", "Hide to Tray or Wake Window"),
            ("Alt+O / Alt+T", "Cycle Opacity / Toggle Stealth"),
        ]
        for keys, desc in shortcuts:
            about_text.insert(tk.END, f"  {keys:<14} ", "key")
            about_text.insert(tk.END, f"{desc}\n")

        about_text.insert(tk.END, "\nPowered by Google Gemini Flash Pool • Local .env API Key", "dim")
        about_text.config(state=tk.DISABLED)

    def toggle_about_page(self):
        """Switches cleanly between the Solver split view and the About page."""
        if self.about_visible:
            self.about_card.pack_forget()
            self.paned.pack(fill=tk.BOTH, expand=True)
            self.about_visible = False
            self.btn_about.config(text="ℹ️ About", bg="#1e2433", fg="#93c5fd")
            self.set_process("Ready • Hitbullseye MCQ Search & Solve Active [Alt+H]", state="ready")
        else:
            self.paned.pack_forget()
            self.about_card.pack(fill=tk.BOTH, expand=True)
            self.about_visible = True
            self.btn_about.config(text="← Back", bg=self.c_accent_dsa, fg="#ffffff")
            self.set_process("Viewing About Page • github.com/PRUDHVI0143/ai_copilot", state="ready")

    # =======================================================
    # RATE LIMIT / SEARCH CHANCE TRACKER LOOP
    # =======================================================
    def chance_meter_loop(self):
        """Continuously refreshes the search chance badge and countdown."""
        remaining, max_rpm, reset_in, total_today = self.chance_tracker.get_status()

        if remaining >= 10:
            self.chance_badge.config(
                text=f"⚡ {remaining}/{max_rpm}",
                bg="#14532d",
                fg="#4ade80"
            )
        elif remaining >= 5:
            self.chance_badge.config(
                text=f"⚡ {remaining}/{max_rpm}",
                bg="#713f12",
                fg="#fde047"
            )
        else:
            self.chance_badge.config(
                text=f"⚠️ {remaining}/{max_rpm} ({int(reset_in)}s)",
                bg="#7f1d1d",
                fg="#fca5a5"
            )

        self.footer_model_lbl.config(
            text=f"Model: Gemini 3.5 Flash Lite • Solved Today: {total_today}"
        )

        self.root.after(1000, self.chance_meter_loop)

    # =======================================================
    # GLOBAL HOTKEY LISTENER (Clean, Bullseye, DSA, Wake)
    # =======================================================
    def start_global_hotkey_listener(self):
        """
        Multi-engine global hotkey listener:
        - Engine 1: keyboard hook library (low-level WH_KEYBOARD_LL)
        - Engine 2: Win32 GetAsyncKeyState polling (infallible hardware level)
        """
        # Engine 1: keyboard hook library
        if keyboard:
            try:
                # Clean Key (Alt+X / F4 / F9)
                keyboard.add_hotkey('alt+x', lambda: self.root.after(0, self.clean_all), suppress=False)
                keyboard.add_hotkey('f4', lambda: self.root.after(0, self.clean_all), suppress=False)
                keyboard.add_hotkey('f9', lambda: self.root.after(0, self.clean_all), suppress=False)

                # Solve Keys (MCQ Search & Solve: Alt+H / Alt+M / F2, DSA: Alt+8, FullStack: Alt+9)
                keyboard.add_hotkey('alt+h', lambda: self.root.after(0, lambda: self.trigger_solve("hitbullseye")), suppress=False)
                keyboard.add_hotkey('alt+m', lambda: self.root.after(0, lambda: self.trigger_solve("hitbullseye")), suppress=False)
                keyboard.add_hotkey('f2', lambda: self.root.after(0, lambda: self.trigger_solve("hitbullseye")), suppress=False)
                keyboard.add_hotkey('alt+8', lambda: self.root.after(0, lambda: self.trigger_solve("dsa")), suppress=False)
                keyboard.add_hotkey('alt+9', lambda: self.root.after(0, lambda: self.trigger_solve("fullstack")), suppress=False)
                keyboard.add_hotkey('alt+7', lambda: self.root.after(0, lambda: self.trigger_solve("text")), suppress=False)
                keyboard.add_hotkey('alt+6', lambda: self.root.after(0, lambda: self.trigger_solve("sql")), suppress=False)
                keyboard.add_hotkey('alt+g', lambda: self.root.after(0, self.toggle_ghost_typing), suppress=False)
                keyboard.add_hotkey('alt+l', lambda: self.root.after(0, self.cycle_language), suppress=False)

                # Screen & Clipboard (Alt+S, Alt+B, Alt+C, Alt+V)
                keyboard.add_hotkey('alt+s', lambda: self.root.after(0, self.snap_screen_to_preview), suppress=False)
                keyboard.add_hotkey('alt+b', lambda: self.root.after(0, self.add_to_buffer), suppress=False)
                keyboard.add_hotkey('alt+c', lambda: self.root.after(0, self.copy_code), suppress=False)
                keyboard.add_hotkey('alt+v', lambda: self.root.after(0, self.sync_clipboard_now), suppress=False)

                # Window Control (Alt+D, F8, Alt+Q, Alt+O, Alt+T)
                keyboard.add_hotkey('alt+d', lambda: self.root.after(0, self.toggle_visibility), suppress=False)
                keyboard.add_hotkey('f8', lambda: self.root.after(0, self.toggle_visibility), suppress=False)
                keyboard.add_hotkey('alt+q', lambda: self.root.after(0, self.toggle_visibility), suppress=False)
                keyboard.add_hotkey('alt+o', lambda: self.root.after(0, self.cycle_opacity), suppress=False)
                keyboard.add_hotkey('alt+t', lambda: self.root.after(0, self.toggle_stealth_mode), suppress=False)
            except Exception as e:
                print(f"[Warning] keyboard hook error: {e}")

        # Engine 2: Hardware-level GetAsyncKeyState polling (infallible fallback)
        def polling_loop():
            last_press_time = {}
            min_debounce = 0.35  # seconds

            def can_fire(key_name: str) -> bool:
                now = time.time()
                last = last_press_time.get(key_name, 0.0)
                if now - last > min_debounce:
                    last_press_time[key_name] = now
                    return True
                return False

            while True:
                try:
                    alt = (user32.GetAsyncKeyState(VK_MENU) & 0x8000) != 0

                    # 1. Clean Key: Alt+X or F4 or F9
                    x_down = (user32.GetAsyncKeyState(VK_X) & 0x8000) != 0
                    f4_down = (user32.GetAsyncKeyState(VK_F4) & 0x8000) != 0
                    f9_down = (user32.GetAsyncKeyState(VK_F9) & 0x8000) != 0
                    if ((alt and x_down) or f4_down or f9_down) and can_fire("clean"):
                        self.root.after(0, self.clean_all)

                    # 2. MCQ Search & Solve: Alt+H (Primary), Alt+M, or F2
                    h_down = (user32.GetAsyncKeyState(VK_H) & 0x8000) != 0
                    m_down = (user32.GetAsyncKeyState(VK_M) & 0x8000) != 0
                    f2_down = (user32.GetAsyncKeyState(VK_F2) & 0x8000) != 0
                    if ((alt and (h_down or m_down)) or f2_down) and can_fire("bullseye"):
                        self.root.after(0, lambda: self.trigger_solve("hitbullseye"))

                    # 3. DSA Coding: Alt+8
                    k8_down = (user32.GetAsyncKeyState(VK_8) & 0x8000) != 0
                    if (alt and k8_down) and can_fire("dsa"):
                        self.root.after(0, lambda: self.trigger_solve("dsa"))

                    # 4. FullStack: Alt+9
                    k9_down = (user32.GetAsyncKeyState(VK_9) & 0x8000) != 0
                    if (alt and k9_down) and can_fire("fs"):
                        self.root.after(0, lambda: self.trigger_solve("fullstack"))

                    # 4b. Text Question: Alt+7, SQL: Alt+6, Ghost Typing: Alt+G
                    k7_down = (user32.GetAsyncKeyState(VK_7) & 0x8000) != 0
                    if (alt and k7_down) and can_fire("text_q"):
                        self.root.after(0, lambda: self.trigger_solve("text"))

                    k6_down = (user32.GetAsyncKeyState(VK_6) & 0x8000) != 0
                    if (alt and k6_down) and can_fire("sql_q"):
                        self.root.after(0, lambda: self.trigger_solve("sql"))

                    g_down = (user32.GetAsyncKeyState(VK_G) & 0x8000) != 0
                    if (alt and g_down) and can_fire("ghost"):
                        self.root.after(0, self.toggle_ghost_typing)

                    l_down = (user32.GetAsyncKeyState(VK_L) & 0x8000) != 0
                    if (alt and l_down) and can_fire("lang"):
                        self.root.after(0, self.cycle_language)

                    # 5. Snap Screen: Alt+S
                    s_down = (user32.GetAsyncKeyState(VK_S) & 0x8000) != 0
                    if (alt and s_down) and can_fire("snap"):
                        self.root.after(0, self.snap_screen_to_preview)

                    # 6. Copy Code: Alt+C
                    c_down = (user32.GetAsyncKeyState(VK_C) & 0x8000) != 0
                    if (alt and c_down) and can_fire("copy"):
                        self.root.after(0, self.copy_code)

                    # 7. Add to Buffer: Alt+B
                    b_down = (user32.GetAsyncKeyState(VK_B) & 0x8000) != 0
                    if (alt and b_down) and can_fire("buffer"):
                        self.root.after(0, self.add_to_buffer)

                    # 8. Wake / Hide: Alt+D, F8, Alt+Q
                    d_down = (user32.GetAsyncKeyState(VK_D) & 0x8000) != 0
                    q_down = (user32.GetAsyncKeyState(VK_Q) & 0x8000) != 0
                    f8_down = (user32.GetAsyncKeyState(VK_F8) & 0x8000) != 0
                    if ((alt and (d_down or q_down)) or f8_down) and can_fire("wake"):
                        self.root.after(0, self.toggle_visibility)

                    # 9. Opacity: Alt+O
                    o_down = (user32.GetAsyncKeyState(VK_O) & 0x8000) != 0
                    if (alt and o_down) and can_fire("opacity"):
                        self.root.after(0, self.cycle_opacity)

                    # 10. Stealth Toggle: Alt+T
                    t_down = (user32.GetAsyncKeyState(VK_T) & 0x8000) != 0
                    if (alt and t_down) and can_fire("stealth"):
                        self.root.after(0, self.toggle_stealth_mode)

                except Exception:
                    pass
                time.sleep(0.04)

        threading.Thread(target=polling_loop, daemon=True).start()

    def _init_tray_icon(self):
        """Creates and starts the Windows notification area tray icon."""
        ico_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "copilot.ico")
        self.tray_icon = WindowsTrayIcon(
            tooltip="AI Copilot • Click to Show/Hide (Alt+D / F8)",
            icon_path=ico_path if os.path.exists(ico_path) else None,
            on_toggle=lambda: self.root.after(0, self.toggle_visibility),
            on_minimize=lambda: self.root.after(0, lambda: self.minimize_to_tray(notify=True)),
            on_ghost=lambda: self.root.after(0, self.toggle_ghost_typing),
            on_clean=lambda: self.root.after(0, self.clean_all),
            on_terminal=lambda: self.root.after(0, self.open_terminal_cli),
            on_about=lambda: self.root.after(0, self.open_about_from_tray),
            on_exit=lambda: self.root.after(0, self.on_close),
        )
        self.tray_icon.start()

    def _on_window_unmap(self, event=None):
        """Redirects standard taskbar minimize button directly into System Tray mode."""
        try:
            if event is not None and event.widget is self.root and self.root.state() == "iconic":
                self.minimize_to_tray(notify=True)
        except Exception:
            pass

    def minimize_to_tray(self, notify: bool = False):
        """Minimizes the floating window into the Windows system tray while keeping hotkeys active."""
        try:
            self.root.withdraw()
        except Exception:
            pass
        self.is_visible = False
        self.set_process("Minimized to System Tray • Background hotkeys active", state="ready")
        if notify and self.tray_icon and not self._tray_notified:
            self._tray_notified = True
            self.tray_icon.show_balloon(
                "AI Copilot in System Tray",
                "Running in background. Press Alt+D / F8 or click tray icon to reopen."
            )

    def open_about_from_tray(self):
        if not self.is_visible:
            self.wake_up()
        if not self.about_visible:
            self.toggle_about_page()

    def open_terminal_cli(self):
        """Opens the interactive Terminal CLI (cli.py) in a separate console window."""
        bat_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "start_terminal.bat")
        if os.path.exists(bat_path):
            subprocess.Popen(["cmd", "/c", "start", "AI Copilot Terminal", bat_path])
        else:
            cli_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cli.py")
            subprocess.Popen(["cmd", "/c", "start", "AI Copilot Terminal", sys.executable, cli_path])

    def toggle_visibility(self):
        """Wakes up or minimizes floating window to tray cleanly."""
        try:
            is_viewable = bool(self.root.winfo_viewable())
            if self.is_visible and is_viewable:
                self.minimize_to_tray(notify=False)
            else:
                self.wake_up()
        except Exception:
            if self.is_visible:
                self.minimize_to_tray(notify=False)
            else:
                self.wake_up()

    def wake_up(self):
        """Forces the window to the front without triggering browser tab-switch detection."""
        try:
            self.root.deiconify()
            self.root.state("normal")
            self.root.attributes("-topmost", True)
            self.root.update_idletasks()

            hwnd = self.root.winfo_id()
            parent = user32.GetParent(hwnd) or hwnd

            if self.stealth_mode:
                # Stealth show: SW_SHOWNOACTIVATE prevents browser focus loss
                user32.ShowWindow(parent, SW_SHOWNOACTIVATE)
                user32.SetWindowPos(parent, -1, 0, 0, 0, 0, SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
            else:
                self.root.lift()
                self.root.focus_force()
                user32.ShowWindow(parent, SW_RESTORE)
                user32.SetForegroundWindow(parent)
        except Exception:
            pass

        self.is_visible = True
        self.set_process("Awakened • Stealth Active [Alt+D / F8]", state="ready")
        self.sync_clipboard_now(silent=True)

    def set_process(self, text: str, state: str = "busy"):
        self.process_lbl.config(text=text)
        if state == "busy":
            self.status_dot.config(fg=self.c_amber)
        elif state == "ready":
            self.status_dot.config(fg=self.c_emerald)
        elif state == "error":
            self.status_dot.config(fg=self.c_rose)

    def toggle_autosync(self):
        self.auto_sync_clipboard = not self.auto_sync_clipboard
        if self.auto_sync_clipboard:
            self.btn_autosync.config(text="⚡ Auto-Sync: ON", fg="#38bdf8")
            self.set_process("Clipboard auto-sync active", state="ready")
        else:
            self.btn_autosync.config(text="⚡ Auto-Sync: OFF", fg=self.c_text_dim)
            self.set_process("Clipboard auto-sync paused", state="ready")

    # =======================================================
    # CLIPBOARD MONITOR & PREVIEW
    # =======================================================
    def clipboard_monitor_loop(self):
        """Monitors Windows clipboard for newly copied question text or images."""
        if self.auto_sync_clipboard:
            try:
                current_text = self.root.clipboard_get()
                if current_text and current_text != self.last_copied_text:
                    clean = current_text.strip()
                    if clean != self.last_solution_copied and len(clean) >= 3:
                        self.last_copied_text = current_text
                        self.load_copied_question(clean, source="Clipboard (Auto)")
            except Exception:
                try:
                    img = ImageGrab.grabclipboard()
                    if img is not None and isinstance(img, Image.Image):
                        if img != self.current_preview_image:
                            self.load_copied_image(img, source="Clipboard Image")
                except Exception:
                    pass

        self.root.after(600, self.clipboard_monitor_loop)

    def sync_clipboard_now(self, silent=False):
        """Manually pulls the copied question from clipboard into the preview."""
        pulled = False
        try:
            txt = self.root.clipboard_get()
            if txt and txt.strip():
                clean = txt.strip()
                self.last_copied_text = txt
                self.load_copied_question(clean, source="Clipboard")
                pulled = True
        except Exception:
            pass

        if not pulled:
            try:
                img = ImageGrab.grabclipboard()
                if img is not None and isinstance(img, Image.Image):
                    self.load_copied_image(img, source="Clipboard Image")
                    pulled = True
            except Exception:
                pass

        if pulled and not silent:
            self.set_process("Copied question loaded into preview", state="ready")
        elif not pulled and not silent:
            self.set_process("Clipboard is empty or contains non-readable data", state="error")

    def load_copied_question(self, text: str, source: str = "Clipboard"):
        """Displays question text in the dedicated preview place."""
        self.q_text.delete("1.0", tk.END)
        self.q_text.insert(tk.END, text)
        words = len(text.split())
        chars = len(text)
        self.q_source_pill.config(
            text=f"📋 {source} • {words}w | {chars}c",
            fg="#93c5fd"
        )
        self.set_process(f"Question preview loaded ({words} words)", state="ready")

    def load_copied_image(self, img: Image.Image, source: str = "Image"):
        """Displays copied image in the preview place."""
        self.current_preview_image = img
        self.update_thumbnail_preview(img)
        self.q_source_pill.config(
            text=f"🖼 {source} [{img.width}x{img.height}]",
            fg="#fde047"
        )
        self.set_process(f"Image preview loaded ({img.width}x{img.height})", state="ready")

    def on_question_text_changed(self, event=None):
        text = self.q_text.get("1.0", tk.END).strip()
        if text:
            words = len(text.split())
            chars = len(text)
            self.q_source_pill.config(text=f"📝 Question ({words}w | {chars}c)", fg=self.c_text_main)
        else:
            self.q_source_pill.config(text="[Empty Question]", fg=self.c_text_dim)

    def update_thumbnail_preview(self, pil_img: Image.Image):
        """Displays image thumbnail in question preview."""
        try:
            target_w = 102
            target_h = 56
            thumb = pil_img.copy()
            thumb.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
            self.thumb_photo = ImageTk.PhotoImage(thumb)
            self.thumb_lbl.config(image=self.thumb_photo, text="")
        except Exception:
            self.thumb_lbl.config(text="[Preview Error]", image="")

    # =======================================================
    # SCREENSHOT CAPTURE & BUFFER
    # =======================================================
    def snap_screen_to_preview(self):
        """Captures full screen snapshot into question preview (Alt+S)."""
        self.set_process("📸 Capturing screen snapshot...", state="busy")
        if self.stealth_mode and self.capture_protection:
            # WDA_EXCLUDEFROMCAPTURE excludes this window: capture directly without hiding!
            self._do_snap_preview()
        else:
            self.root.withdraw()
            self.root.after(200, self._do_snap_preview)

    def _do_snap_preview(self):
        try:
            ss = capture_full_screen()
            self.current_preview_image = ss
            self.update_thumbnail_preview(ss)
            self.q_source_pill.config(text=f"📸 Photo [{ss.width}x{ss.height}]", fg="#38bdf8")
            self.btn_solve_photo.config(text="🔍 Solve Photo", bg="#059669", fg="#ffffff")
            if not (self.stealth_mode and self.capture_protection):
                self.wake_up()
            self.set_process("Photo captured [Alt+S] • Click 'Solve Photo' to search & solve", state="ready")
        except Exception as e:
            if not (self.stealth_mode and self.capture_protection):
                self.wake_up()
            self.set_process(f"Snapshot failed: {e}", state="error")

    def solve_captured_photo(self):
        """Searches & solves the photo captured by Alt+S (or snaps & solves if none yet)."""
        if self.about_visible:
            self.toggle_about_page()
        if self.current_preview_image is not None or self.screenshot_buffer:
            self.trigger_solve("auto_photo")
            return

        remaining, _, reset_in, _ = self.chance_tracker.get_status()
        if remaining <= 0:
            self.set_process(f"Rate limit reached! Wait {int(reset_in)}s for reset.", state="error")
            return

        self.chance_tracker.record_query()
        self.set_process("[1/3] 📸 Capturing photo & solving...", state="busy")
        if self.stealth_mode and self.capture_protection:
            self._process_solve("auto_photo", auto_capture=True)
        else:
            self.root.withdraw()
            self.root.after(200, lambda: self._process_solve("auto_photo", auto_capture=True))

    def add_to_buffer(self):
        """Captures multi-part screenshot to buffer (Alt+B)."""
        self.set_process("📸 Capturing to buffer (Alt+B)...", state="busy")
        if self.stealth_mode and self.capture_protection:
            self._do_add_to_buffer()
        else:
            self.root.withdraw()
            self.root.after(200, self._do_add_to_buffer)

    def _do_add_to_buffer(self):
        try:
            ss = capture_full_screen()
            self.screenshot_buffer.append(ss)
            self.update_thumbnail_preview(ss)
            if not (self.stealth_mode and self.capture_protection):
                self.wake_up()
            count = len(self.screenshot_buffer)
            self.buffer_badge.config(text=f"📁 {count} in Buffer")
            self.q_source_pill.config(text=f"📁 Buffer ({count} SS)", fg="#fde047")
            self.set_process(f"Added SS #{count} to buffer [Alt+B]", state="ready")
        except Exception as e:
            if not (self.stealth_mode and self.capture_protection):
                self.wake_up()
            self.set_process(f"Buffer capture failed: {e}", state="error")

    # =======================================================
    # CLEAN KEY & RESET ALL (Primary User Feature)
    # =======================================================
    def clean_all(self):
        """
        Instant Clean Key (Alt+X / F4 / F9):
        Wipes question text, screenshots, thumbnails, solution text,
        multi-part buffer, and resets clipboard tracking.
        """
        self.stop_ghost_typing(silent=True)
        self.last_solve_category = None

        # 1. Clear question text
        self.q_text.delete("1.0", tk.END)

        # 2. Clear image preview & thumbnail
        self.current_preview_image = None
        self.thumb_photo = None
        self.thumb_lbl.config(image="", text="No Photo\n[Alt+S]")
        self.btn_solve_photo.config(text="🔍 Search & Solve", bg="#7c3aed", fg="#ffffff")

        # 3. Clear solution text & metadata
        self.a_text.delete("1.0", tk.END)
        self.a_meta_lbl.config(text="")

        # 4. Clear screenshot buffer
        self.screenshot_buffer.clear()
        self.buffer_badge.config(text="")

        # 5. Clear clipboard tracking to prevent unwanted re-pasting
        self.last_copied_text = ""
        self.last_solution_copied = ""

        # 6. Reset question pill status
        self.q_source_pill.config(text="[Cleaned / Ready]", fg=self.c_text_dim)

        # 7. Update status bar and flash button
        self.set_process("🧹 All fields cleaned • Ready for next question [Alt+X / F4]", state="ready")
        self.btn_clr_all.config(text="✓ Cleaned!\n[Done]", bg="#059669")
        self.root.after(1200, lambda: self.btn_clr_all.config(text="🧹 Clean All\n[Alt+X / F4]", bg=self.c_clean))

    def clear_question(self):
        """Clears only the question text, image, and buffer."""
        self.q_text.delete("1.0", tk.END)
        self.screenshot_buffer.clear()
        self.current_preview_image = None
        self.thumb_lbl.config(image="", text="No Photo\n[Alt+S]")
        self.btn_solve_photo.config(text="🔍 Search & Solve", bg="#7c3aed", fg="#ffffff")
        self.thumb_photo = None
        self.buffer_badge.config(text="")
        self.last_copied_text = ""
        self.q_source_pill.config(text="[Cleared]", fg=self.c_text_dim)
        self.set_process("Cleared question preview", state="ready")

    def clear_answer(self):
        """Clears only the solution text."""
        self.stop_ghost_typing(silent=True)
        self.last_solve_category = None
        self.a_text.delete("1.0", tk.END)
        self.a_meta_lbl.config(text="")
        self.last_solution_copied = ""
        self.set_process("Cleared solution", state="ready")

    # =======================================================
    # GHOST TYPING (Key-by-Key Coding & Text Output)
    # =======================================================
    def _get_own_hwnds(self):
        try:
            hwnd = self.root.winfo_id()
            parent = user32.GetParent(hwnd) or hwnd
            return {hwnd, parent}
        except Exception:
            return set()

    def _on_escape_key(self):
        if self.ghost_typer.is_active:
            self.stop_ghost_typing()
        else:
            self.clean_all()

    def _looks_like_code(self, text: str) -> bool:
        """Detects programming / SQL code so code solutions never fall back to Plain mode."""
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines:
            return False
        code_prefixes = (
            "import ", "package ", "class ", "public ", "private ", "protected ",
            "def ", "from ", "#include", "using ", "function ", "const ", "let ",
            "var ", "struct ", "template", "SELECT ", "INSERT ", "UPDATE ", "CREATE ",
        )
        if any(ln.startswith(code_prefixes) for ln in lines):
            return True
        if any(ln.endswith((";", "{", "};")) for ln in lines) and any("{" in ln or "}" in ln for ln in lines):
            return True
        return False

    def _is_ghost_eligible(self, solution_text: str) -> tuple[bool, str]:
        if not solution_text:
            return False, "No coding or text solution loaded to Ghost Type."
        if self.last_solve_category in ("hitbullseye", "mcq"):
            return False, "Ghost Typing is only for coding & text questions (disabled for MCQ)."
        stripped = solution_text.lstrip()
        if self.last_solve_category is None and (
            stripped.startswith("🎯 ANSWER:") or stripped.startswith("Answer:")
        ):
            return False, "Ghost Typing is only for coding & text questions (disabled for MCQ)."
        if self.last_solve_category not in ("dsa", "fullstack", "sql", "text", None):
            return False, "Ghost Typing is only for coding & text questions."
        return True, ""

    def cycle_ghost_profile(self):
        """Cycles Ghost Typing editor compatibility mode (Smart IDE -> Indent Only -> Plain)."""
        self.current_ghost_profile_idx = (self.current_ghost_profile_idx + 1) % len(self.ghost_profiles)
        self.selected_ghost_profile = self.ghost_profiles[self.current_ghost_profile_idx]
        self.btn_ghost_profile.config(text=f"⚙️ Editor:\n{self.selected_ghost_profile}")
        self.set_process(f"Ghost Editor Mode: {self.selected_ghost_profile}", state="ready")

    def toggle_ghost_typing(self):
        """Arms or stops Ghost Typing for coding and text answers (Alt+G)."""
        if self.ghost_typer.is_active:
            self.stop_ghost_typing()
            return

        solution = self.a_text.get("1.0", tk.END).strip()
        ok, err_msg = self._is_ghost_eligible(solution)
        if not ok:
            self.set_process(f"👻 {err_msg}", state="error")
            return

        profile = "Plain" if (self.last_solve_category == "text" and not self._looks_like_code(solution)) else self.selected_ghost_profile
        self.a_text.tag_remove("ghost_done", "1.0", tk.END)
        if self.ghost_typer.start(solution, profile=profile, language=self.selected_language):
            total = len(solution.replace("\r\n", "\n").replace("\r", "\n"))
            self.btn_ghost.config(
                text=f"👻 Ghost: ON\n(0/{total})",
                bg="#059669",
                fg="#ffffff",
            )
            self.set_process(
                f"👻 Ghost Typing ARMED ({profile}, {total} chars) • Type a-z or 1-9",
                state="ready",
            )

    def stop_ghost_typing(self, silent: bool = False):
        was_active = self.ghost_typer.is_active
        self.ghost_typer.stop(cancelled=True, notify=not silent)
        self.a_text.tag_remove("ghost_done", "1.0", tk.END)
        self.btn_ghost.config(
            text="👻 Ghost: OFF\n[Alt+G]",
            bg="#312e81",
            fg="#c7d2fe",
        )
        if was_active and not silent:
            self.set_process("👻 Ghost Typing stopped", state="ready")

    def _on_ghost_progress(self, idx: int, total: int):
        try:
            self.btn_ghost.config(text=f"👻 Ghost: ON\n({idx}/{total})")
            self.a_text.tag_remove("ghost_done", "1.0", tk.END)
            self.a_text.tag_add("ghost_done", "1.0", f"1.0+{idx}c")
            self.a_text.see(f"1.0+{idx}c")
        except Exception:
            pass

    def _on_ghost_finished(self, cancelled: bool):
        self.btn_ghost.config(
            text="👻 Ghost: OFF\n[Alt+G]",
            bg="#312e81",
            fg="#c7d2fe",
        )
        if cancelled:
            self.a_text.tag_remove("ghost_done", "1.0", tk.END)
            self.set_process("👻 Ghost Typing cancelled", state="ready")
        else:
            self.set_process("✓ Ghost Typing finished typing full solution!", state="ready")

    def copy_code(self):
        """Copies solution text/code to system clipboard (Alt+C)."""
        code = self.a_text.get("1.0", tk.END).strip()
        if code:
            self.last_solution_copied = code
            self.root.clipboard_clear()
            self.root.clipboard_append(code)
            self.a_meta_lbl.config(text="✓ Copied!")
            self.set_process("Solution copied to clipboard [Alt+C]", state="ready")
            self.btn_copy_code.config(text="✓ Copied!\n[Done]", bg="#10b981")
            self.root.after(1600, lambda: self.btn_copy_code.config(text="📋 Copy Code\n[Alt+C]", bg=self.c_emerald))

    # =======================================================
    # AI SOLVE WORKFLOW (Hitbullseye & Coding)
    # =======================================================
    def trigger_solve(self, category: str = "hitbullseye"):
        """
        Solves active question.
        - For Hitbullseye: extracts active MCQ/Aptitude from screen directly.
        - For DSA / FullStack: outputs pure code.
        """
        if self.about_visible:
            self.toggle_about_page()

        remaining, max_rpm, reset_in, _ = self.chance_tracker.get_status()
        if remaining <= 0:
            self.set_process(f"Rate limit reached! Wait {int(reset_in)}s for reset.", state="error")
            return

        q_text = self.q_text.get("1.0", tk.END).strip()
        has_buffer = bool(self.screenshot_buffer)
        has_img = self.current_preview_image is not None

        # Record query chance
        self.chance_tracker.record_query()

        # If question text or image already loaded, solve immediately
        if q_text or has_buffer or has_img:
            self.set_process(f"[1/3] ⚡ Preparing {category.upper()} query...", state="busy")
            self._process_solve(category)
        else:
            # Auto-capture screen if preview is empty
            self.set_process(f"[1/3] 📸 Capturing screen ({category.upper()})...", state="busy")
            if self.stealth_mode and self.capture_protection:
                # Instant capture without window hiding or focus flipping
                self._process_solve(category, auto_capture=True)
            else:
                self.root.withdraw()
                self.root.after(200, lambda: self._process_solve(category, auto_capture=True))

    def _process_solve(self, category: str, auto_capture: bool = False):
        images_to_send = []

        if self.screenshot_buffer:
            stitched = stitch_images_vertically(self.screenshot_buffer)
            images_to_send = [stitched]
            self.update_thumbnail_preview(stitched)
            self.screenshot_buffer.clear()
            self.buffer_badge.config(text="")
        elif auto_capture:
            try:
                ss = capture_full_screen()
                images_to_send = [ss]
                self.current_preview_image = ss
                self.update_thumbnail_preview(ss)
            except Exception as e:
                if not (self.stealth_mode and self.capture_protection):
                    self.wake_up()
                self.set_process(f"Screen capture failed: {e}", state="error")
                return
        elif self.current_preview_image:
            images_to_send = [self.current_preview_image]

        if not (self.stealth_mode and self.capture_protection):
            self.wake_up()

        cat_display = (
            "Photo Auto-Solve"
            if category == "auto_photo"
            else ("Hitbullseye MCQ" if category == "hitbullseye" else category.upper())
        )
        lang_suffix = (
            f" • {self.selected_language}"
            if category in ("dsa", "fullstack", "auto_photo") and self.selected_language != "Auto"
            else ""
        )
        self.set_process(f"[2/3] ⚡ Searching & Solving with Gemini ({cat_display}{lang_suffix})...", state="busy")

        q_prompt = self.q_text.get("1.0", tk.END).strip()
        lang_choice = self.selected_language

        def worker():
            start_t = time.time()
            res, model_used, duration = self.solver.solve(
                category=category, 
                user_prompt=q_prompt, 
                images=images_to_send if images_to_send else None,
                progress_cb=lambda msg: self.root.after(0, lambda: self.set_process(f"[2/3] ⚡ {msg}", state="busy")),
                language=lang_choice,
            )

            # Strip code markdown fences if in coding or auto_photo mode
            clean_res = res.strip()
            had_code_fence = False
            if category in ("dsa", "fullstack", "sql", "auto_photo"):
                if clean_res.startswith("```"):
                    lines = clean_res.splitlines()
                    if len(lines) >= 2 and lines[-1].strip() == "```":
                        clean_res = "\n".join(lines[1:-1])
                        had_code_fence = True

            effective_cat = category
            if category == "auto_photo":
                stripped = clean_res.lstrip()
                if stripped.startswith(("🎯 ANSWER:", "Answer:")):
                    effective_cat = "hitbullseye"
                elif had_code_fence or self._looks_like_code(clean_res):
                    effective_cat = "dsa"
                else:
                    effective_cat = "text"

            self.root.after(0, lambda: self._display_solution(clean_res, model_used, duration, effective_cat))

        threading.Thread(target=worker, daemon=True).start()

    def _display_solution(self, result: str, model_used: str, duration: float, category: str):
        self.stop_ghost_typing(silent=True)
        self.last_solve_category = category
        if not self.is_visible:
            self.wake_up()
        self.a_text.delete("1.0", tk.END)
        self.a_text.insert(tk.END, result)

        # Highlight answer key in Bullseye mode
        if category in ("hitbullseye", "mcq"):
            self.format_mcq_answer_highlight()

        self.a_meta_lbl.config(text=f"⏱ {duration:.1f}s • {model_used}")
        if category in ("dsa", "fullstack", "sql", "text"):
            self.set_process(
                f"[3/3] Completed in {duration:.1f}s • Alt+G Ghost Type | Alt+X Clean",
                state="ready",
            )
        else:
            self.set_process(
                f"[3/3] Completed in {duration:.1f}s • Ready [Alt+X Clean | Alt+H Solve]",
                state="ready",
            )

    def format_mcq_answer_highlight(self):
        """Highlights ANSWER and EXPLANATION lines in the solution text."""
        try:
            content = self.a_text.get("1.0", tk.END)
            lines = content.splitlines()
            for idx, line in enumerate(lines):
                line_idx = idx + 1
                if "ANSWER:" in line or "🎯" in line:
                    self.a_text.tag_add("ans_gold", f"{line_idx}.0", f"{line_idx}.end")
                elif "EXPLANATION" in line or "STEPS" in line or "💡" in line:
                    self.a_text.tag_add("sub_head", f"{line_idx}.0", f"{line_idx}.end")
                elif line.strip().startswith("•") or line.strip().startswith("-"):
                    self.a_text.tag_add("step_txt", f"{line_idx}.0", f"{line_idx}.end")
        except Exception:
            pass

    def on_close(self):
        if self.ghost_typer:
            try:
                self.ghost_typer.shutdown()
            except Exception:
                pass
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        if keyboard:
            try:
                keyboard.unhook_all()
            except Exception:
                pass
        self.root.destroy()


def check_and_create_mutex():
    """Ensures single instance, waking up existing window if already open."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    if "-f" in sys.argv or "--force" in sys.argv or "--restart" in sys.argv:
        for title in ("AI Copilot • Hitbullseye & Code (3:4)", "AI Code Copilot • 3:4 Display"):
            old_hwnd = user32.FindWindowW(None, title)
            if old_hwnd:
                user32.PostMessageW(old_hwnd, 0x0010, 0, 0)  # WM_CLOSE
                time.sleep(0.35)
        return k32.CreateMutexW(None, False, MUTEX_NAME)

    mutex = k32.CreateMutexW(None, False, MUTEX_NAME)
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        hwnd = user32.FindWindowW(None, "AI Copilot • Hitbullseye & Code (3:4)")
        if not hwnd:
            hwnd = user32.FindWindowW(None, "AI Code Copilot • 3:4 Display")
        if hwnd:
            user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
            user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
            return None
        else:
            return mutex
    return mutex


if __name__ == "__main__":
    mutex = check_and_create_mutex()
    if not mutex:
        sys.exit(0)

    root = tk.Tk()
    app = Modern3x4CodingAssistant(root)
    root.mainloop()
