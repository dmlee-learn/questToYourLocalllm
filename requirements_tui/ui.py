from __future__ import annotations

import os
import re
import shutil
import textwrap
import unicodedata


class Style:
    RESET = "\033[0m"
    DIM = "\033[2m"
    BOLD = "\033[1m"
    CYAN = "\033[36m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    RED = "\033[31m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    BORDER = "\033[38;5;245m"


ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def color(text: str, code: str) -> str:
    return f"{code}{text}{Style.RESET}"


def clear_screen() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def terminal_width(default: int = 110) -> int:
    return max(88, shutil.get_terminal_size((default, 32)).columns)


def visible_width(value: str) -> int:
    plain = ANSI_RE.sub("", value)
    width = 0
    for char in plain:
        width += 2 if unicodedata.east_asian_width(char) in {"F", "W"} else 1
    return width


def crop_plain(value: str, width: int) -> str:
    plain = ANSI_RE.sub("", value)
    result = []
    used = 0
    for char in plain:
        char_width = 2 if unicodedata.east_asian_width(char) in {"F", "W"} else 1
        if used + char_width > width:
            break
        result.append(char)
        used += char_width
    return "".join(result)


def fit(value: str, width: int) -> str:
    if visible_width(value) > width:
        value = crop_plain(value, max(0, width - 1)) + "…"
    return value + (" " * max(0, width - visible_width(value)))


def wrap(value: str, width: int) -> list[str]:
    return textwrap.wrap(value, width=max(10, width), replace_whitespace=False) or [""]


def panel(title: str, lines: list[str], width: int, height: int | None = None) -> list[str]:
    inner = max(8, width - 4)
    rendered = [
        color("+" + "-" * (width - 2) + "+", Style.BORDER),
        color("|", Style.BORDER) + " " + color(fit(title, inner), Style.CYAN + Style.BOLD) + " " + color("|", Style.BORDER),
        color("+" + "-" * (width - 2) + "+", Style.BORDER),
    ]

    content = lines[:]
    if height is not None:
        content = content[: max(0, height - 4)]
        content += [""] * max(0, height - 4 - len(content))

    for line in content:
        rendered.append(color("|", Style.BORDER) + " " + fit(line, inner) + " " + color("|", Style.BORDER))

    rendered.append(color("+" + "-" * (width - 2) + "+", Style.BORDER))
    return rendered


def join_columns(left: list[str], right: list[str], gap: int = 1) -> list[str]:
    height = max(len(left), len(right))
    left_width = visible_width(left[0]) if left else 0
    right_width = visible_width(right[0]) if right else 0
    rows = []
    for index in range(height):
        left_line = left[index] if index < len(left) else " " * left_width
        right_line = right[index] if index < len(right) else " " * right_width
        rows.append(left_line + (" " * gap) + right_line)
    return rows


def status_text(status: str) -> str:
    normalized = status.upper()
    if normalized == "OK":
        return color("OK", Style.GREEN + Style.BOLD)
    if normalized == "RUN":
        return color("RUN", Style.YELLOW + Style.BOLD)
    if normalized == "WAIT":
        return color("WAIT", Style.BLUE)
    if normalized == "SKIP":
        return color("SKIP", Style.DIM)
    if normalized == "ERR":
        return color("ERR", Style.RED + Style.BOLD)
    return status


def render_dashboard(
    title: str,
    pipeline: list[tuple[str, str, str]],
    main_title: str,
    main_lines: list[str],
    side_title: str,
    side_lines: list[str],
    events: list[str],
    message: str | list[str],
    main_height: int = 15,
    bottom_height: int = 7,
    message_title: str = "Command Message",
) -> None:
    clear_screen()
    width = min(terminal_width(), 132)
    right_width = 30
    left_width = width - right_width - 1

    pipeline_lines = [color(title, Style.MAGENTA + Style.BOLD)]
    for name, status, detail in pipeline:
        pipeline_lines.append(f"{status_text(status):<14} {fit(name, 18)} {fit(detail, left_width - 38)}")

    message_lines = [message] if isinstance(message, str) else message
    top_left = panel("Pipeline", pipeline_lines, left_width, height=9)
    top_right = panel(side_title, side_lines, right_width, height=9)
    main = panel(main_title, main_lines, left_width, height=main_height)
    side = panel("Files", file_lines(), right_width, height=main_height)
    bottom_left = panel("Events", events[-3:], left_width, height=bottom_height)
    bottom_right = panel(message_title, message_lines, right_width, height=bottom_height)

    for line in join_columns(top_left, top_right):
        print(line)
    for line in join_columns(main, side):
        print(line)
    for line in join_columns(bottom_left, bottom_right):
        print(line)


def file_lines() -> list[str]:
    docs = []
    logs = []
    if os.path.isdir("docs"):
        docs = sorted(name for name in os.listdir("docs") if name.endswith(".md"))[-3:]
    if os.path.isdir("logs"):
        logs = sorted(name for name in os.listdir("logs") if name.endswith(".md"))[-2:]
    items = docs + logs
    if not items:
        return [color("(empty)", Style.DIM)]
    return items
