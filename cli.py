import argparse
import os
import subprocess
import sys
import threading
import time
from typing import Optional

from PIL import Image, ImageGrab

from ai_solver import GeminiSolver
from config import LANGUAGE_ALIASES, LANGUAGE_OPTIONS, SYSTEM_PROMPTS
from ghost_typer import GhostTyper
from screen_capture import capture_full_screen

REPO_URL = "https://github.com/PRUDHVI0143/ai_copilot"
VALID_MODES = tuple(SYSTEM_PROMPTS.keys())


def read_clipboard_text() -> str:
    """Reads text from the Windows clipboard without initializing a GUI window."""
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=5,
        )
        if res.returncode == 0 and res.stdout:
            return res.stdout.strip()
    except Exception:
        pass
    return ""


def write_clipboard_text(text: str) -> bool:
    """Writes text to the Windows clipboard via PowerShell Set-Clipboard."""
    try:
        res = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "$val = [Console]::In.ReadToEnd(); Set-Clipboard -Value $val",
            ],
            input=text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=5,
        )
        return res.returncode == 0
    except Exception:
        return False


def strip_code_fences(text: str, category: str) -> str:
    """Strips surrounding markdown code fences for code-only output modes."""
    clean = text.strip()
    if category in ("dsa", "fullstack", "sql") and clean.startswith("```"):
        lines = clean.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            return "\n".join(lines[1:-1])
    return clean


def print_about():
    """Prints project information and repository details to the terminal."""
    print(
        "\n=== AI Copilot (Terminal CLI) ===\n"
        "Version : 2.0\n"
        f"GitHub  : {REPO_URL}\n"
        f"Modes   : {', '.join(VALID_MODES)}\n"
        f"Langs   : {', '.join(LANGUAGE_OPTIONS)}\n"
        "Engine  : Google Gemini Flash pool (loaded from local .env)\n"
        "Usage   : Run `python cli.py` for interactive mode or `python cli.py -h` for flags.\n"
    )


def print_help():
    """Prints interactive CLI commands."""
    print(
        "\nCommands:\n"
        "  <text>               Ask or paste a single-line question to solve\n"
        "  /multi               Enter multi-line input (end with a line containing '.')\n"
        f"  /mode <name>         Switch mode ({', '.join(VALID_MODES)})\n"
        f"  /lang <name>         Set output language ({', '.join(LANGUAGE_OPTIONS)})\n"
        "  /paste               Read question text or image from clipboard and solve\n"
        "  /snap                Capture full screen and solve\n"
        "  /img <path>          Solve from a local image file\n"
        "  /copy                Copy last solution to clipboard\n"
        "  /ghost [mode]        Ghost-type coding/text output (ide | indent | plain)\n"
        "  /clear               Clear terminal screen\n"
        "  /about               Show About info\n"
        "  /help                Show this help\n"
        "  /exit                Exit CLI\n"
    )


def normalize_language(raw: str) -> Optional[str]:
    """Normalizes user language inputs (e.g., py, cpp, js) to supported option names."""
    return LANGUAGE_ALIASES.get(raw.strip().lower())


def solve_once(
    solver: GeminiSolver,
    mode: str,
    prompt: str = "",
    image: Optional[Image.Image] = None,
    auto_copy: bool = False,
    language: str = "Auto",
) -> str:
    """Submits a query to GeminiSolver and prints the result to stdout."""
    lang_label = f" • {language}" if language != "Auto" and mode in ("dsa", "fullstack") else ""
    print(f"\n[*] Solving in [{mode}{lang_label}] mode...")
    res, model_used, duration = solver.solve(
        category=mode,
        user_prompt=prompt,
        images=image,
        progress_cb=lambda msg: print(f"    {msg}"),
        language=language,
    )
    output = strip_code_fences(res, mode)
    print(f"\n--- Solution ({model_used} • {duration:.2f}s) ---")
    print(output)
    print("-" * 40)

    if auto_copy and output and model_used not in ("None", "Failed"):
        if write_clipboard_text(output):
            print("[✓] Copied solution to clipboard.")
    return output


def read_multiline_input() -> str:
    """Reads lines until a line containing only '.' is entered."""
    print("Paste/type multi-line question, then enter '.' on its own line to submit:")
    lines = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip() == ".":
            break
        lines.append(line)
    return "\n".join(lines).strip()


def run_ghost_typing_cli(solution: str, mode: str, language: str = "Auto", profile: Optional[str] = None):
    """Arms Ghost Typing in terminal mode for coding/text solutions until finished or Esc."""
    if not solution:
        print("[!] No solution loaded. Solve a coding or text question first.")
        return
    if mode in ("hitbullseye", "mcq"):
        print("[!] Ghost Typing is only for coding and text questions (disabled for MCQ).")
        return

    chosen_profile = profile or ("Plain" if mode == "text" else "Smart IDE")
    done_event = threading.Event()
    cancelled_flag = [False]

    def on_finish(cancelled: bool):
        cancelled_flag[0] = cancelled
        done_event.set()

    typer = GhostTyper(on_finish=on_finish)
    typer.start(solution, profile=chosen_profile, language=language)
    print(
        f"\n[👻] Ghost Typing ARMED ({len(solution)} chars, mode: {mode}, profile: {chosen_profile}).\n"
        "     Click into your editor/textbox and type any a-z or 1-9 key.\n"
        "     Press Esc (anywhere) or Ctrl+C here to stop."
    )
    try:
        while not done_event.wait(0.2):
            pass
    except KeyboardInterrupt:
        cancelled_flag[0] = True
        typer.stop(cancelled=True, notify=False)
    finally:
        typer.shutdown()

    if cancelled_flag[0]:
        print("\n[👻] Ghost Typing stopped.")
    else:
        print("\n[✓] Ghost Typing finished typing full solution.")


def interactive_loop(solver: GeminiSolver, initial_mode: str, initial_lang: str = "Auto"):
    """Runs the interactive terminal prompt loop."""
    mode = initial_mode
    language = initial_lang
    last_solution = ""
    last_mode = initial_mode
    print(f"AI Copilot Terminal CLI • Mode: [{mode}] • Lang: [{language}] • Type /help for commands.")

    while True:
        try:
            tag = f"{mode}|{language}" if language != "Auto" else mode
            raw = input(f"\n[{tag}]> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not raw:
            continue

        lower = raw.lower()
        if lower in ("/exit", "/quit", "exit", "quit"):
            break
        if lower == "/help":
            print_help()
            continue
        if lower == "/about":
            print_about()
            continue
        if lower == "/clear":
            os.system("cls" if os.name == "nt" else "clear")
            last_solution = ""
            continue
        if lower == "/copy":
            if last_solution and write_clipboard_text(last_solution):
                print("[✓] Copied last solution to clipboard.")
            else:
                print("[!] Nothing to copy or clipboard unavailable.")
            continue
        if lower.startswith("/ghost"):
            parts = raw.split(maxsplit=1)
            prof_map = {"ide": "Smart IDE", "smart": "Smart IDE", "indent": "Indent Only", "plain": "Plain"}
            prof = prof_map.get(parts[1].strip().lower()) if len(parts) == 2 else None
            run_ghost_typing_cli(last_solution, last_mode, language=language, profile=prof)
            continue
        if lower.startswith("/mode"):
            parts = raw.split(maxsplit=1)
            if len(parts) == 2 and parts[1].strip().lower() in VALID_MODES:
                mode = parts[1].strip().lower()
                print(f"[*] Switched mode to [{mode}].")
            else:
                print(f"[!] Available modes: {', '.join(VALID_MODES)}")
            continue
        if lower.startswith("/lang"):
            parts = raw.split(maxsplit=1)
            norm = normalize_language(parts[1]) if len(parts) == 2 else None
            if norm:
                language = norm
                print(f"[*] Output language set to [{language}].")
            else:
                print(f"[!] Supported languages: {', '.join(LANGUAGE_OPTIONS)}")
            continue
        if lower == "/multi":
            prompt = read_multiline_input()
            if prompt:
                last_solution = solve_once(solver, mode, prompt=prompt, language=language)
                last_mode = mode
            continue
        if lower == "/paste":
            txt = read_clipboard_text()
            if txt:
                print(f"[*] Loaded {len(txt)} chars from clipboard.")
                last_solution = solve_once(solver, mode, prompt=txt, language=language)
                last_mode = mode
                continue
            try:
                img = ImageGrab.grabclipboard()
                if isinstance(img, Image.Image):
                    print(f"[*] Loaded image [{img.width}x{img.height}] from clipboard.")
                    last_solution = solve_once(solver, mode, image=img, language=language)
                    last_mode = mode
                    continue
            except Exception:
                pass
            print("[!] Clipboard is empty or unsupported.")
            continue
        if lower == "/snap":
            try:
                img = capture_full_screen()
                print(f"[*] Captured screen [{img.width}x{img.height}].")
                last_solution = solve_once(solver, mode, image=img, language=language)
                last_mode = mode
            except Exception as e:
                print(f"[!] Screen capture failed: {e}")
            continue
        if lower.startswith("/img"):
            parts = raw.split(maxsplit=1)
            if len(parts) != 2:
                print("[!] Usage: /img <path_to_image>")
                continue
            path = parts[1].strip().strip('"')
            try:
                with Image.open(path) as im:
                    img = im.copy()
                last_solution = solve_once(solver, mode, image=img, language=language)
                last_mode = mode
            except Exception as e:
                print(f"[!] Failed to open image: {e}")
            continue

        last_solution = solve_once(solver, mode, prompt=raw, language=language)
        last_mode = mode


def main():
    parser = argparse.ArgumentParser(
        description="AI Copilot Terminal CLI (Hitbullseye MCQ, DSA, FullStack, SQL)"
    )
    parser.add_argument("prompt", nargs="*", help="Question text to solve directly")
    parser.add_argument(
        "-m",
        "--mode",
        choices=VALID_MODES,
        default="hitbullseye",
        help="Solver mode (default: hitbullseye)",
    )
    parser.add_argument(
        "-l",
        "--lang",
        default="Auto",
        help="Output coding language: Auto, Python, Java, C, C++, JavaScript",
    )
    parser.add_argument("-i", "--image", help="Path to question screenshot image")
    parser.add_argument("-s", "--screen", action="store_true", help="Capture full screen and solve")
    parser.add_argument("-c", "--clipboard", action="store_true", help="Read text/image from clipboard")
    parser.add_argument("--copy", action="store_true", help="Copy output solution to clipboard")
    parser.add_argument("--about", action="store_true", help="Show About info and exit")

    args = parser.parse_args()
    if args.about:
        print_about()
        return

    language = normalize_language(args.lang)
    if not language:
        print(f"[!] Unsupported language '{args.lang}'. Supported: {', '.join(LANGUAGE_OPTIONS)}")
        sys.exit(1)

    solver = GeminiSolver()
    prompt_text = " ".join(args.prompt).strip()
    img = None

    if args.image:
        with Image.open(args.image) as im:
            img = im.copy()
    elif args.screen:
        img = capture_full_screen()
    elif args.clipboard:
        prompt_text = read_clipboard_text()
        if not prompt_text:
            clip_img = ImageGrab.grabclipboard()
            if isinstance(clip_img, Image.Image):
                img = clip_img
            else:
                print("[!] Clipboard is empty or contains unsupported content.")
                sys.exit(1)

    if prompt_text or img is not None:
        solve_once(solver, args.mode, prompt=prompt_text, image=img, auto_copy=args.copy, language=language)
    else:
        interactive_loop(solver, args.mode, initial_lang=language)


if __name__ == "__main__":
    main()
