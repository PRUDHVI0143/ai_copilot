import ctypes
from ctypes import wintypes
import queue
import threading
from typing import Callable, Iterable, Optional, Set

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
VK_LWIN = 0x5B
VK_RWIN = 0x5C

GHOST_MAGIC_EXTRA = 0x47485354  # 'GHST' marker to ignore our own injected keys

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


class GhostTyper:
    """
    Keystroke-driven output typer for coding and text solutions.
    When armed, pressing any alphanumeric key (a-z, 0-9) types the next character
    of the loaded solution into the active editor until finished or cancelled.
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
        self._text = ""
        self._index = 0
        self._suppressed_vks: Set[int] = set()
        self._char_queue: queue.Queue[Optional[str]] = queue.Queue()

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

    def get_progress(self) -> tuple[int, int]:
        with self._lock:
            return self._index, len(self._text)

    def start(self, text: str) -> bool:
        """Arms ghost typing with normalized text. Returns False if empty."""
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        if not normalized:
            return False

        self._drain_queue()
        with self._lock:
            self._text = normalized
            self._index = 0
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
        self.stop(cancelled=True)
        self._char_queue.put(None)
        if self._hook_thread_id:
            user32.PostThreadMessageW(self._hook_thread_id, WM_QUIT, 0, 0)

    def _drain_queue(self):
        while not self._char_queue.empty():
            try:
                self._char_queue.get_nowait()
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
            ch = self._char_queue.get()
            if ch is None:
                break
            send_unicode_char(ch)

    def _hook_loop(self):
        self._hook_thread_id = kernel32.GetCurrentThreadId()

        def low_level_handler(nCode, wParam, lParam):
            if nCode >= 0 and lParam:
                info = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents

                # Always pass through our own injected events or synthetic events
                if info.dwExtraInfo == GHOST_MAGIC_EXTRA or (info.flags & LLKHF_INJECTED):
                    return user32.CallNextHookEx(self._hook_handle, nCode, wParam, lParam)

                vk = info.vkCode
                is_down = wParam in (WM_KEYDOWN, WM_SYSKEYDOWN)
                is_up = wParam in (WM_KEYUP, WM_SYSKEYUP)

                with self._lock:
                    active = self._active

                if not active:
                    return user32.CallNextHookEx(self._hook_handle, nCode, wParam, lParam)

                # Suppress matching key-up for any key-down we suppressed
                if is_up:
                    with self._lock:
                        if vk in self._suppressed_vks:
                            self._suppressed_vks.discard(vk)
                            return 1
                    return user32.CallNextHookEx(self._hook_handle, nCode, wParam, lParam)

                if is_down:
                    # Esc disarms Ghost Typing cleanly
                    if vk == VK_ESCAPE:
                        with self._lock:
                            self._active = False
                            self._suppressed_vks.clear()
                        self._drain_queue()
                        if self.on_finish:
                            self.on_finish(True)
                        return 1

                    # Allow shortcuts (Alt+..., Ctrl+..., Win+...) and own window typing
                    if self._modifiers_down() or self._is_ignored_foreground():
                        return user32.CallNextHookEx(self._hook_handle, nCode, wParam, lParam)

                    if is_ghost_trigger_vk(vk):
                        next_char = None
                        done_now = False
                        idx = 0
                        total = 0

                        with self._lock:
                            if self._active and self._index < len(self._text):
                                next_char = self._text[self._index]
                                self._index += 1
                                idx = self._index
                                total = len(self._text)
                                self._suppressed_vks.add(vk)
                                if self._index >= len(self._text):
                                    self._active = False
                                    done_now = True

                        if next_char is not None:
                            self._char_queue.put(next_char)
                            if self.on_progress:
                                self.on_progress(idx, total)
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
