import ctypes
from ctypes import wintypes
import queue
import threading
from typing import Callable, Iterable, List, Optional, Set, Tuple

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012

LLKHF_INJECTED = 0x10

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

VK_BACK = 0x08
VK_TAB = 0x09
VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_ESCAPE = 0x1B
VK_END = 0x23
VK_DOWN = 0x28
VK_LWIN = 0x5B
VK_RWIN = 0x5C

GHOST_MAGIC_EXTRA = 0x47485354  # 'GHST' marker to ignore our own injected keys

GHOST_PROFILES = ["Smart IDE", "Indent Only", "Plain"]

LRESULT = ctypes.c_ssize_t
ULONG_PTR = ctypes.c_size_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", _INPUT_UNION),
    ]


user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.UnhookWindowsHookEx.restype = wintypes.BOOL
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = wintypes.SHORT
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
kernel32.GetCurrentThreadId.restype = wintypes.DWORD


ActionOp = Tuple[str, object]
GhostStep = Tuple[int, List[ActionOp]]


def is_ghost_trigger_vk(vk_code: int) -> bool:
    """Matches alphanumeric keys a-z and 0-9 (including numpad digits)."""
    if 0x41 <= vk_code <= 0x5A:  # A-Z
        return True
    if 0x30 <= vk_code <= 0x39:  # 0-9 (includes 1-9)
        return True
    if 0x60 <= vk_code <= 0x69:  # Numpad 0-9
        return True
    return False


def _send_vk(vk: int):
    down = INPUT(type=INPUT_KEYBOARD)
    down.union.ki = KEYBDINPUT(wVk=vk, wScan=0, dwFlags=0, time=0, dwExtraInfo=GHOST_MAGIC_EXTRA)
    up = INPUT(type=INPUT_KEYBOARD)
    up.union.ki = KEYBDINPUT(wVk=vk, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=GHOST_MAGIC_EXTRA)
    arr = (INPUT * 2)(down, up)
    user32.SendInput(2, arr, ctypes.sizeof(INPUT))


def _send_shift_tab():
    s_down = INPUT(type=INPUT_KEYBOARD)
    s_down.union.ki = KEYBDINPUT(wVk=VK_SHIFT, wScan=0, dwFlags=0, time=0, dwExtraInfo=GHOST_MAGIC_EXTRA)
    t_down = INPUT(type=INPUT_KEYBOARD)
    t_down.union.ki = KEYBDINPUT(wVk=VK_TAB, wScan=0, dwFlags=0, time=0, dwExtraInfo=GHOST_MAGIC_EXTRA)
    t_up = INPUT(type=INPUT_KEYBOARD)
    t_up.union.ki = KEYBDINPUT(wVk=VK_TAB, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=GHOST_MAGIC_EXTRA)
    s_up = INPUT(type=INPUT_KEYBOARD)
    s_up.union.ki = KEYBDINPUT(wVk=VK_SHIFT, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=GHOST_MAGIC_EXTRA)
    arr = (INPUT * 4)(s_down, t_down, t_up, s_up)
    user32.SendInput(4, arr, ctypes.sizeof(INPUT))


def send_unicode_char(ch: str):
    """Injects a single character into the active window using Win32 SendInput."""
    if ch == "\n":
        _send_vk(VK_RETURN)
        return
    if ch == "\t":
        _send_vk(VK_TAB)
        return

    utf16 = ch.encode("utf-16-le")
    inputs = []
    for i in range(0, len(utf16), 2):
        code_unit = int.from_bytes(utf16[i : i + 2], "little")
        down = INPUT(type=INPUT_KEYBOARD)
        down.union.ki = KEYBDINPUT(
            wVk=0, wScan=code_unit, dwFlags=KEYEVENTF_UNICODE, time=0, dwExtraInfo=GHOST_MAGIC_EXTRA
        )
        up = INPUT(type=INPUT_KEYBOARD)
        up.union.ki = KEYBDINPUT(
            wVk=0,
            wScan=code_unit,
            dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP,
            time=0,
            dwExtraInfo=GHOST_MAGIC_EXTRA,
        )
        inputs.extend((down, up))

    if inputs:
        arr = (INPUT * len(inputs))(*inputs)
        user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))


def _execute_ops(ops: List[ActionOp]):
    for kind, val in ops:
        if kind == "char":
            send_unicode_char(val)
        elif kind == "vk":
            _send_vk(val)
        elif kind == "shift_tab":
            _send_shift_tab()
        elif kind == "step_close_brace":
            # Moves past the editor's auto-inserted '}' on the line below
            _send_vk(VK_DOWN)
            _send_vk(VK_END)


def _is_python_code(text: str, language: str) -> bool:
    if language == "Python":
        return True
    if language in ("Java", "C", "C++", "JavaScript"):
        return False
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    has_braces = any("{" in ln or ln.endswith(";") for ln in lines)
    has_py_kw = any(ln.startswith(("def ", "class ", "from ", "import ")) and not ln.endswith(";") for ln in lines)
    return has_py_kw and not has_braces


def _analyze_code_braces(line: str) -> Tuple[int, int]:
    """
    Counts unmatched '{' opened and leading '}' closed on a line outside strings/comments.
    Returns (leading_closes, net_trailing_opens).
    """
    in_str = None
    escaped = False
    depth = 0
    leading_closes = 0
    seen_non_close = False

    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if escaped:
            escaped = False
            i += 1
            continue
        if in_str:
            if ch == "\\":
                escaped = True
            elif ch == in_str:
                in_str = None
            i += 1
            continue

        if ch in ('"', "'", "`"):
            seen_non_close = True
            in_str = ch
            i += 1
            continue
        if ch == "/" and i + 1 < n and line[i + 1] == "/":
            break

        if ch == "}" and not seen_non_close and depth == 0:
            leading_closes += 1
        elif ch == "{":
            seen_non_close = True
            depth += 1
        elif ch == "}":
            seen_non_close = True
            if depth > 0:
                depth -= 1
        elif not ch.isspace():
            seen_non_close = True
        i += 1

    return leading_closes, depth


def compile_ghost_steps(text: str, profile: str = "Smart IDE", language: str = "Auto") -> List[GhostStep]:
    """
    Compiles solution text into keystroke-driven GhostStep operations.
    - 'Plain': emits every character verbatim (best for Notepad / plain textboxes).
    - 'Indent Only': avoids over-tabbing in auto-indenting editors while typing all braces.
    - 'Smart IDE': avoids over-tabbing AND skips duplicate auto-closed '}' braces in IDEs/web editors.
    """
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized:
        return []

    if profile == "Plain":
        return [(idx + 1, [("char", ch)]) for idx, ch in enumerate(normalized)]

    lines = normalized.split("\n")
    steps: List[GhostStep] = []

    if _is_python_code(normalized, language):
        indent_unit = 4
        for ln in lines:
            lead = len(ln) - len(ln.lstrip(" "))
            if lead > 0:
                indent_unit = min(lead, 4) if lead in (2, 4) else lead
                break

        editor_indent = 0
        offset = 0
        for idx, line in enumerate(lines):
            stripped = line.lstrip(" \t")
            lead_chars = len(line) - len(stripped)
            prefix_ops: List[ActionOp] = []

            if stripped:
                actual_indent = sum(indent_unit if c == "\t" else 1 for c in line[:lead_chars])
                if actual_indent < editor_indent:
                    dedents = max(1, round((editor_indent - actual_indent) / max(1, indent_unit)))
                    for _ in range(dedents):
                        prefix_ops.append(("shift_tab", None))
                elif actual_indent > editor_indent:
                    # Add extra spaces only if previous line did not end with ':' (continuation)
                    prev_stripped = lines[idx - 1].strip() if idx > 0 else ""
                    if not prev_stripped.endswith(":"):
                        for _ in range(actual_indent - editor_indent):
                            prefix_ops.append(("char", " "))

                for c_idx, ch in enumerate(stripped):
                    pos = offset + lead_chars + c_idx + 1
                    ops: List[ActionOp] = []
                    if c_idx == 0 and prefix_ops:
                        ops.extend(prefix_ops)
                    ops.append(("char", ch))
                    steps.append((pos, ops))

                editor_indent = actual_indent + (indent_unit if stripped.endswith(":") else 0)

            offset += len(line)
            if idx < len(lines) - 1:
                offset += 1
                steps.append((offset, [("vk", VK_RETURN)]))
        return steps

    # Brace-language mode (Java, C, C++, JavaScript, SQL, etc.)
    smart_close = profile == "Smart IDE"
    open_multiline_braces = 0
    offset = 0

    for idx, line in enumerate(lines):
        stripped = line.lstrip(" \t")
        lead_len = len(line) - len(stripped)
        leading_closes, net_opens = _analyze_code_braces(stripped)

        if stripped:
            closes_to_step = min(leading_closes, open_multiline_braces) if smart_close else 0
            open_multiline_braces -= closes_to_step

            for c_idx, ch in enumerate(stripped):
                pos = offset + lead_len + c_idx + 1
                if c_idx < closes_to_step and ch == "}":
                    steps.append((pos, [("step_close_brace", None)]))
                else:
                    steps.append((pos, [("char", ch)]))

            if smart_close and net_opens > 0 and idx < len(lines) - 1:
                open_multiline_braces += net_opens

        offset += len(line)
        if idx < len(lines) - 1:
            offset += 1
            next_stripped = lines[idx + 1].lstrip(" \t")
            next_closes, _ = _analyze_code_braces(next_stripped)
            # In Smart IDE mode, skip the Enter right before an auto-closed '}' unless this line just opened '{'
            if smart_close and open_multiline_braces > 0 and next_closes > 0 and net_opens == 0:
                continue
            steps.append((offset, [("vk", VK_RETURN)]))

    return steps


class GhostTyper:
    """
    Keystroke-driven output typer for coding and text solutions.
    When armed, pressing any alphanumeric key (a-z, 0-9) runs the next step
    of the compiled solution in the active editor until finished or cancelled.
    """

    def __init__(
        self,
        on_progress: Optional[Callable[[int, int], None]] = None,
        on_finish: Optional[Callable[[bool], None]] = None,
        ignored_hwnds_provider: Optional[Callable[[], Iterable[int]]] = None,
    ):
        self.on_progress = on_progress
        self.on_finish = on_finish
        self.ignored_hwnds_provider = ignored_hwnds_provider

        self._lock = threading.Lock()
        self._active = False
        self._total_chars = 0
        self._steps: List[GhostStep] = []
        self._step_index = 0
        self._suppressed_vks: Set[int] = set()
        self._op_queue: queue.Queue[Optional[List[ActionOp]]] = queue.Queue()

        self._hook_handle = None
        self._hook_proc_ref = None
        self._hook_thread_id = None
        self._hook_ready = threading.Event()
        self._shutdown_flag = False

        self._sender_thread = threading.Thread(target=self._sender_loop, daemon=True)
        self._sender_thread.start()

        self._hook_thread = threading.Thread(target=self._hook_loop, daemon=True)
        self._hook_thread.start()
        self._hook_ready.wait(timeout=2.0)

    @property
    def is_active(self) -> bool:
        with self._lock:
            return self._active

    def get_progress(self) -> Tuple[int, int]:
        with self._lock:
            if not self._steps:
                return 0, self._total_chars
            if self._step_index == 0:
                return 0, self._total_chars
            return self._steps[self._step_index - 1][0], self._total_chars

    def start(self, text: str, profile: str = "Smart IDE", language: str = "Auto") -> bool:
        """Arms ghost typing with compiled keystroke steps. Returns False if empty."""
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        steps = compile_ghost_steps(normalized, profile=profile, language=language)
        if not steps:
            return False

        self._drain_queue()
        with self._lock:
            self._total_chars = len(normalized)
            self._steps = steps
            self._step_index = 0
            self._suppressed_vks.clear()
            self._active = True
        return True

    def stop(self, cancelled: bool = True, notify: bool = True):
        """Disarms ghost typing immediately."""
        was_active = False
        with self._lock:
            was_active = self._active
            self._active = False
            self._suppressed_vks.clear()
        self._drain_queue()
        if notify and was_active and self.on_finish:
            self.on_finish(cancelled)

    def shutdown(self):
        """Unhooks and shuts down background threads."""
        self._shutdown_flag = True
        self.stop(cancelled=True, notify=False)
        self._op_queue.put(None)
        if self._hook_thread_id:
            user32.PostThreadMessageW(self._hook_thread_id, WM_QUIT, 0, 0)

    def _drain_queue(self):
        while not self._op_queue.empty():
            try:
                self._op_queue.get_nowait()
            except queue.Empty:
                break

    def _modifiers_down(self) -> bool:
        for vk in (VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN):
            if (user32.GetAsyncKeyState(vk) & 0x8000) != 0:
                return True
        return False

    def _is_ignored_foreground(self) -> bool:
        if not self.ignored_hwnds_provider:
            return False
        try:
            fg = user32.GetForegroundWindow()
            return fg in set(self.ignored_hwnds_provider())
        except Exception:
            return False

    def _sender_loop(self):
        while not self._shutdown_flag:
            ops = self._op_queue.get()
            if ops is None:
                break
            _execute_ops(ops)

    def _hook_loop(self):
        self._hook_thread_id = kernel32.GetCurrentThreadId()

        def low_level_handler(nCode, wParam, lParam):
            if nCode >= 0 and lParam:
                info = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents

                if info.dwExtraInfo == GHOST_MAGIC_EXTRA or (info.flags & LLKHF_INJECTED):
                    return user32.CallNextHookEx(self._hook_handle, nCode, wParam, lParam)

                vk = info.vkCode
                is_down = wParam in (WM_KEYDOWN, WM_SYSKEYDOWN)
                is_up = wParam in (WM_KEYUP, WM_SYSKEYUP)

                with self._lock:
                    active = self._active

                if not active:
                    return user32.CallNextHookEx(self._hook_handle, nCode, wParam, lParam)

                if is_up:
                    with self._lock:
                        if vk in self._suppressed_vks:
                            self._suppressed_vks.discard(vk)
                            return 1
                    return user32.CallNextHookEx(self._hook_handle, nCode, wParam, lParam)

                if is_down:
                    if vk == VK_ESCAPE:
                        with self._lock:
                            self._active = False
                            self._suppressed_vks.clear()
                        self._drain_queue()
                        if self.on_finish:
                            self.on_finish(True)
                        return 1

                    if self._modifiers_down() or self._is_ignored_foreground():
                        return user32.CallNextHookEx(self._hook_handle, nCode, wParam, lParam)

                    if is_ghost_trigger_vk(vk):
                        step_ops = None
                        done_now = False
                        disp_pos = 0
                        total = 0

                        with self._lock:
                            if self._active and self._step_index < len(self._steps):
                                disp_pos, step_ops = self._steps[self._step_index]
                                self._step_index += 1
                                total = self._total_chars
                                self._suppressed_vks.add(vk)
                                if self._step_index >= len(self._steps):
                                    self._active = False
                                    done_now = True

                        if step_ops is not None:
                            self._op_queue.put(step_ops)
                            if self.on_progress:
                                self.on_progress(disp_pos, total)
                            if done_now:
                                with self._lock:
                                    self._suppressed_vks.clear()
                                if self.on_finish:
                                    self.on_finish(False)
                            return 1

            return user32.CallNextHookEx(self._hook_handle, nCode, wParam, lParam)

        self._hook_proc_ref = HOOKPROC(low_level_handler)
        self._hook_handle = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._hook_proc_ref, None, 0)
        self._hook_ready.set()

        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        if self._hook_handle:
            user32.UnhookWindowsHookEx(self._hook_handle)
            self._hook_handle = None
