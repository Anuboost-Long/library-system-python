"""Shared terminal prompts and feedback messages."""

import sys
from re import sub
from time import sleep

from constants.theme import BOLD, CYAN, GRAY, GREEN, RED, RESET

RECORD_DELAY = 0.08

try:
    import termios
    import tty
# Keep expected failures in this operation recoverable.
except ModuleNotFoundError:
    termios = None
    tty = None

try:
    import msvcrt
# Keep expected failures in this operation recoverable.
except ModuleNotFoundError:
    msvcrt = None

def clear_screen() -> None:
    """Clear the terminal and position the cursor at the upper-left corner."""
    # 2J clears the visible screen; 3J also clears scrollback in terminals
    # such as macOS Terminal and iTerm, so prior menus cannot be scrolled to.
    print("\033[3J\033[2J\033[H", end="")


def show_lines(lines: list[str]) -> None:
    """Print a static group of lines."""
    for line in lines:
        print(line)


def show_table(
    headers: list[str],
    descriptions: list[dict[str, str]],
    delay: float = RECORD_DELAY,
) -> None:
    """Render model descriptions as a fixed-width terminal table."""
    rows = [[description[header] for header in headers] for description in descriptions]
    widths = [
        max(len(remove_ansi(header)), *(len(remove_ansi(row[index])) for row in rows))
        for index, header in enumerate(headers)
    ]

    def divider() -> str:
        """Handle divider."""
        return "+" + "+".join("-" * (width + 2) for width in widths) + "+"

    def row(values: list[str]) -> str:
        """Handle row."""
        return "|" + "|".join(
            f" {value}{' ' * (widths[index] - len(remove_ansi(value)))} "
            for index, value in enumerate(values)
        ) + "|"

    print(divider())
    print(row(headers))
    print(divider())

    for index, values in enumerate(rows):
        print(row(values))
        if index < len(rows) - 1:
            sleep(delay)

    print(divider())


def remove_ansi(value: str) -> str:
    """Exclude colour escape codes when calculating terminal column widths."""
    return sub(r"\x1b\[[0-9;]*m", "", value)


def show_header(title: str, subtitle: str = ""):
    """Print a section heading with an optional description."""
    # Each menu loop calls show_header before displaying a new state. Clearing
    # here keeps navigation on one stable terminal screen instead of scrolling.
    clear_screen()
    print(f"\n{BOLD}{title}{RESET}")

    if subtitle:
        print(f"{GRAY}{subtitle}{RESET}")

    print(f"{GRAY}{'=' * 44}{RESET}")


def ask(
    label: str,
    hint: str = "",
    allow_previous: bool = False,
    initial_value: str = "",
) -> str | None:
    """Prompt for a value and optionally let Left Arrow return to the prior field."""
    print(f"\n{CYAN}{BOLD}{label}{RESET}")

    if hint:
        print(f"{GRAY}{hint}{RESET}")

    print(f"{GREEN}>{RESET} ", end="", flush=True)

    if not allow_previous:
        return input().strip()

    if msvcrt is not None:
        return read_windows_form_value(initial_value)

    if not sys.stdin.isatty():
        return input().strip()

    return read_form_value(initial_value)


def read_form_value(initial_value: str) -> str | None:
    """Read a form value while interpreting Left Arrow as previous-field navigation."""
    if termios is None or tty is None:
        return input().strip()

    file_descriptor = sys.stdin.fileno()
    previous_settings = termios.tcgetattr(file_descriptor)
    value = list(initial_value)
    print(initial_value, end="", flush=True)

    try:
        tty.setraw(file_descriptor)

        while True:
            character = sys.stdin.read(1)

            if character in ("\r", "\n"):
                print()
                return "".join(value).strip()

            if character in ("\x7f", "\b"):
                if value:
                    value.pop()
                    print("\b \b", end="", flush=True)
                continue

            if character == "\x1b":
                # Arrow keys arrive as an ANSI escape sequence. Left Arrow is
                # ESC [ D, which is reserved here for previous-field movement.
                if sys.stdin.read(2) == "[D":
                    print()
                    return None
                continue

            if character.isprintable():
                value.append(character)
                print(character, end="", flush=True)
    finally:
        termios.tcsetattr(file_descriptor, termios.TCSADRAIN, previous_settings)


def read_windows_form_value(initial_value: str) -> str | None:
    """Read a form value from the Windows console, including Left Arrow input."""
    if msvcrt is None:
        return input().strip()

    value = list(initial_value)
    print(initial_value, end="", flush=True)

    while True:
        character = msvcrt.getwch()

        if character in ("\r", "\n"):
            print()
            return "".join(value).strip()

        if character in ("\x7f", "\b"):
            if value:
                value.pop()
                print("\b \b", end="", flush=True)
            continue

        if character in ("\x00", "\xe0") and msvcrt.getwch() == "K":
            print()
            return None

        if character.isprintable():
            value.append(character)
            print(character, end="", flush=True)


def wait_for_acknowledgement() -> None:
    """Keep an alert visible until the user has had a chance to read it."""
    # Some IDE terminals do not report isatty() consistently. Always waiting
    # here prevents the menu redraw from hiding a successful or failed action.
    input(f"\n{GRAY}Press Enter to continue.{RESET}")


def show_error(message: str):
    """Display an error and wait before the next screen can redraw."""
    print(f"\n{RED}Error: {message}{RESET}")
    wait_for_acknowledgement()


def show_success(message: str):
    """Display a success confirmation and wait before the next screen redraws."""
    print(f"\n{GREEN}{message}{RESET}")
    wait_for_acknowledgement()
