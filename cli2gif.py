#!/usr/bin/env python3
"""
cli2gif.py — Records the execution of any CLI program into a terminal-style GIF.

Basic usage (non-interactive program):
    python3 cli2gif.py --cmd "./my_program --flag" --out demo.gif

Interactive usage (with a JSON steps file):
    python3 cli2gif.py --cmd "./GameOfLife.exe" --steps steps.json --out demo.gif
"""

import argparse
import json
import os
import queue
import re
import select
import shlex
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont

try:
    import pty
    import termios
    HAS_PTY = True
except ImportError:
    pty = None  # type: ignore
    termios = None  # type: ignore
    HAS_PTY = False

try:
    import winpty  # type: ignore
    HAS_WINPTY = True
except ImportError:
    winpty = None  # type: ignore
    HAS_WINPTY = False


@dataclass(frozen=True)
class Theme:
    bg: Tuple[int, int, int]
    bar: Tuple[int, int, int]
    fg: Tuple[int, int, int]
    title: Tuple[int, int, int]
    ansi: Dict[int, Tuple[int, int, int]]


def _make_ansi(
    black, red, green, yellow, blue, magenta, cyan, white,
    b_black=None, b_red=None, b_green=None, b_yellow=None,
    b_blue=None, b_magenta=None, b_cyan=None, b_white=None,
) -> Dict[int, Tuple[int, int, int]]:
    return {
        30: black, 31: red, 32: green, 33: yellow,
        34: blue, 35: magenta, 36: cyan, 37: white,
        90: b_black or black, 91: b_red or red, 92: b_green or green,
        93: b_yellow or yellow, 94: b_blue or blue, 95: b_magenta or magenta,
        96: b_cyan or cyan, 97: b_white or white,
    }


THEMES: Dict[str, Theme] = {
    "catppuccin-mocha": Theme(
        bg=(30, 30, 46),
        bar=(24, 24, 37),
        fg=(205, 214, 244),
        title=(166, 173, 200),
        ansi=_make_ansi(
            (69, 71, 90), (243, 139, 168), (166, 227, 161), (249, 226, 175),
            (137, 180, 250), (203, 166, 247), (148, 226, 213), (205, 214, 244),
            (108, 112, 134), (243, 139, 168), (166, 227, 161), (249, 226, 175),
            (137, 180, 250), (203, 166, 247), (148, 226, 213), (255, 255, 255),
        ),
    ),
    "dracula": Theme(
        bg=(40, 42, 54),
        bar=(33, 34, 44),
        fg=(248, 248, 242),
        title=(189, 147, 249),
        ansi=_make_ansi(
            (33, 34, 44), (255, 85, 85), (80, 250, 123), (241, 250, 140),
            (189, 147, 249), (255, 121, 198), (139, 233, 253), (248, 248, 242),
            (98, 114, 164), (255, 110, 110), (105, 255, 148), (255, 255, 165),
            (214, 172, 255), (255, 146, 223), (164, 255, 255), (255, 255, 255),
        ),
    ),
    "nord": Theme(
        bg=(46, 52, 64),
        bar=(36, 41, 51),
        fg=(216, 222, 233),
        title=(143, 188, 187),
        ansi=_make_ansi(
            (59, 66, 82), (191, 97, 106), (163, 190, 140), (235, 203, 139),
            (129, 161, 193), (180, 142, 173), (136, 192, 208), (229, 233, 240),
            (76, 86, 106), (191, 97, 106), (163, 190, 140), (235, 203, 139),
            (129, 161, 193), (180, 142, 173), (143, 188, 187), (236, 239, 244),
        ),
    ),
    "gruvbox-dark": Theme(
        bg=(40, 40, 40),
        bar=(29, 32, 33),
        fg=(235, 219, 178),
        title=(168, 153, 132),
        ansi=_make_ansi(
            (40, 40, 40), (204, 36, 29), (152, 151, 26), (215, 153, 33),
            (69, 133, 136), (177, 98, 134), (104, 157, 106), (168, 153, 132),
            (146, 131, 116), (251, 73, 52), (184, 187, 38), (250, 189, 47),
            (131, 165, 152), (211, 134, 155), (142, 192, 124), (235, 219, 178),
        ),
    ),
    "solarized-dark": Theme(
        bg=(0, 43, 54),
        bar=(7, 54, 66),
        fg=(131, 148, 150),
        title=(147, 161, 161),
        ansi=_make_ansi(
            (7, 54, 66), (220, 50, 47), (133, 153, 0), (181, 137, 0),
            (38, 139, 210), (211, 54, 130), (42, 161, 152), (238, 232, 213),
            (88, 110, 117), (203, 75, 22), (133, 153, 0), (181, 137, 0),
            (38, 139, 210), (108, 113, 196), (42, 161, 152), (253, 246, 227),
        ),
    ),
    "solarized-light": Theme(
        bg=(253, 246, 227),
        bar=(238, 232, 213),
        fg=(101, 123, 131),
        title=(88, 110, 117),
        ansi=_make_ansi(
            (7, 54, 66), (220, 50, 47), (133, 153, 0), (181, 137, 0),
            (38, 139, 210), (211, 54, 130), (42, 161, 152), (238, 232, 213),
            (88, 110, 117), (203, 75, 22), (133, 153, 0), (181, 137, 0),
            (38, 139, 210), (108, 113, 196), (42, 161, 152), (0, 43, 54),
        ),
    ),
    "tokyo-night": Theme(
        bg=(26, 27, 38),
        bar=(22, 22, 30),
        fg=(192, 202, 245),
        title=(169, 177, 214),
        ansi=_make_ansi(
            (21, 22, 30), (247, 118, 142), (158, 206, 106), (224, 175, 104),
            (122, 162, 247), (187, 154, 247), (125, 207, 255), (169, 177, 214),
            (65, 72, 104), (247, 118, 142), (158, 206, 106), (224, 175, 104),
            (122, 162, 247), (187, 154, 247), (125, 207, 255), (192, 202, 245),
        ),
    ),
    "one-dark": Theme(
        bg=(40, 44, 52),
        bar=(33, 37, 43),
        fg=(171, 178, 191),
        title=(152, 195, 121),
        ansi=_make_ansi(
            (40, 44, 52), (224, 108, 117), (152, 195, 121), (229, 192, 123),
            (97, 175, 239), (198, 120, 221), (86, 182, 194), (171, 178, 191),
            (92, 99, 112), (224, 108, 117), (152, 195, 121), (229, 192, 123),
            (97, 175, 239), (198, 120, 221), (86, 182, 194), (255, 255, 255),
        ),
    ),
    "monokai": Theme(
        bg=(39, 40, 34),
        bar=(30, 31, 28),
        fg=(248, 248, 242),
        title=(166, 226, 46),
        ansi=_make_ansi(
            (39, 40, 34), (249, 38, 114), (166, 226, 46), (244, 191, 117),
            (102, 217, 239), (174, 129, 255), (161, 239, 228), (248, 248, 242),
            (117, 113, 94), (249, 38, 114), (166, 226, 46), (244, 191, 117),
            (102, 217, 239), (174, 129, 255), (161, 239, 228), (249, 248, 245),
        ),
    ),
}

DEFAULT_THEME = "catppuccin-mocha"

INPUT_COLOR_NAMES: Dict[str, int] = {
    "red": 31,
    "green": 32,
    "yellow": 33,
    "blue": 34,
    "magenta": 35,
    "cyan": 36,
}

ANSI_RE = re.compile(r"\x1b\[([0-9;]*)([A-Za-z])")


def resolve_input_color(color_spec: str, theme: Theme) -> Tuple[int, int, int]:
    spec = color_spec.strip().lower()
    if spec in INPUT_COLOR_NAMES:
        return theme.ansi[INPUT_COLOR_NAMES[spec]]
    if re.fullmatch(r"#[0-9a-f]{6}", spec):
        return (int(spec[1:3], 16), int(spec[3:5], 16), int(spec[5:7], 16))
    raise ValueError(
        f"Invalid --input-color '{color_spec}'. Use one of {', '.join(INPUT_COLOR_NAMES)} or #RRGGBB."
    )


@dataclass
class Cell:
    ch: str = " "
    fg: Tuple[int, int, int] = (205, 214, 244)
    bold: bool = False
    styled: bool = False


AUTO_COLOR_RULES: List[Tuple[re.Pattern, int, int, bool]] = [
    # Banners and horizontal dividers
    (re.compile(r"={3,}.*?={3,}|^\s*-{3,}\s*$"), 0, 35, True),
    # Leaf markers on B+ trees (must run before generic punctuation if matched)
    (re.compile(r"(?<=\])\*"), 0, 33, True),
    # Tree connectors, pipe borders, and brackets
    (re.compile(r"[├└│─|\[\]]"), 0, 90, False),
    # Leading menu item numbers (e.g., "1.", "2 -", "3)")
    (re.compile(r"^\s*(\d+\s*[.\-)])"), 1, 33, True),
    # Interactive prompts (>>, >>>)
    (re.compile(r"^\s*(>>>?)"), 1, 32, True),
    # Field / section labels ending in ':'
    (re.compile(r"(?:^|\|\s*|\t)([A-Za-z][A-Za-z0-9 _/\-]{1,30}:)"), 1, 34, True),
    # Status keywords
    (
        re.compile(
            r"\b(active|compressed!?|success(?:fully)?|completed|ok|done|yes)\b",
            re.IGNORECASE,
        ),
        0,
        32,
        True,
    ),
    (
        re.compile(r"\b(error|failed|invalid|fatal|missing|denied)\b", re.IGNORECASE),
        0,
        31,
        True,
    ),
    (re.compile(r"\b(inactive|warning|exiting|no)\b", re.IGNORECASE), 0, 33, False),
    # CLI flags
    (
        re.compile(r"(?<!\S)(--[a-zA-Z0-9][a-zA-Z0-9\-]*|-[a-zA-Z])(?=\s|$|,|\])"),
        1,
        33,
        False,
    ),
    # Dates (dd/mm/yyyy)
    (re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b"), 0, 35, False),
    # Percentages
    (re.compile(r"\b\d+(?:\.\d+)?%"), 0, 32, True),
    # Common filenames
    (
        re.compile(r"\b[\w.\-]+\.(?:c|h|py|txt|huf|hrm|rh|gif|json|md|exe|sh)\b"),
        0,
        36,
        False,
    ),
    # Standalone numbers / floats
    (re.compile(r"\b\d+(?:\.\d+)?\b"), 0, 33, False),
]


def apply_auto_color(
    row: List[Cell], theme: Theme
) -> Tuple[Tuple[str, Tuple[int, int, int], bool], ...]:
    line = "".join(c.ch for c in row)
    out = [[c.ch, c.fg, c.bold, c.styled] for c in row]

    def paint(start: int, end: int, color: Tuple[int, int, int], bold: bool):
        for idx in range(start, end):
            if not out[idx][3]:
                out[idx][1] = color
                out[idx][2] = bold
                out[idx][3] = True

    for pattern, group_idx, ansi_code, is_bold in AUTO_COLOR_RULES:
        color = theme.ansi[ansi_code]
        for m in pattern.finditer(line):
            s, e = m.span(group_idx)
            if s < e:
                paint(s, e, color, is_bold)

    return tuple((c[0], c[1], c[2]) for c in out)


@dataclass
class TerminalEmulator:
    theme: Theme = field(default_factory=lambda: THEMES[DEFAULT_THEME])
    cols: int = 80
    rows: int = 24
    auto_color: bool = True
    lines: List[List[Cell]] = field(default_factory=lambda: [[]])
    cur_row: int = 0
    cur_col: int = 0
    fg: Tuple[int, int, int] = field(init=False)
    bold: bool = False
    _force_styled: bool = field(default=False, init=False)

    def __post_init__(self):
        self.fg = self.theme.fg

    def _ensure_pos(self):
        while len(self.lines) <= self.cur_row:
            self.lines.append([])
        while len(self.lines[self.cur_row]) < self.cur_col:
            self.lines[self.cur_row].append(Cell(" ", self.theme.fg, False))

    def feed(self, text: str):
        i = 0
        n = len(text)
        while i < n:
            if text[i] == "\x1b":
                m = ANSI_RE.match(text, i)
                if m:
                    params_str, cmd = m.group(1), m.group(2)
                    params = [int(p) for p in params_str.split(";") if p.isdigit()]
                    self._handle_csi(params, cmd)
                    i = m.end()
                    continue
            ch = text[i]
            if ch == "\r":
                self.cur_col = 0
            elif ch == "\n":
                self.cur_row += 1
                self.cur_col = 0
                self._ensure_pos()
            elif ch == "\b":
                self.cur_col = max(0, self.cur_col - 1)
            elif ch >= " " or ch == "\t":
                if ch == "\t":
                    for c in "    ":
                        self._put_char(c)
                else:
                    self._put_char(ch)
            i += 1

    def feed_input(self, text: str, color: Tuple[int, int, int], bold: bool = True):
        saved_fg, saved_bold, saved_force = self.fg, self.bold, self._force_styled
        self.fg = color
        self.bold = bold
        self._force_styled = True
        try:
            self.feed(text)
        finally:
            self.fg, self.bold, self._force_styled = saved_fg, saved_bold, saved_force

    def feed_command(self, cmd: str, input_color: Tuple[int, int, int]):
        token_re = re.compile(r'"[^"]*"|\'[^\']*\'|\s+|[^\s"\']+')
        seen_first = False
        for m in token_re.finditer(cmd):
            tok = m.group(0)
            if tok.isspace():
                self.feed(tok)
                continue
            if not seen_first:
                seen_first = True
                self.feed_input(tok, self.theme.ansi[34], bold=True)
            elif tok[0] in ('"', "'"):
                self.feed_input(tok, self.theme.ansi[35], bold=False)
            elif tok.startswith("-"):
                self.feed_input(tok, self.theme.ansi[33], bold=False)
            else:
                self.feed_input(tok, input_color, bold=False)
        self.feed("\r\n")

    def _put_char(self, ch: str):
        self._ensure_pos()
        is_styled = self._force_styled or (self.fg != self.theme.fg) or self.bold
        cell = Cell(ch, self.fg, self.bold, is_styled)
        if self.cur_col < len(self.lines[self.cur_row]):
            self.lines[self.cur_row][self.cur_col] = cell
        else:
            self.lines[self.cur_row].append(cell)
        self.cur_col += 1

    def _handle_csi(self, params: List[int], cmd: str):
        val = params[0] if params else 1
        if cmd == "A":  # Cursor Up
            self.cur_row = max(0, self.cur_row - val)
        elif cmd == "B":  # Cursor Down
            self.cur_row += val
            self._ensure_pos()
        elif cmd == "C":  # Cursor Forward
            self.cur_col += val
        elif cmd == "D":  # Cursor Back
            self.cur_col = max(0, self.cur_col - val)
        elif cmd in ("H", "f"):  # Home / Position
            r = (params[0] - 1) if len(params) >= 1 else 0
            c = (params[1] - 1) if len(params) >= 2 else 0
            self.cur_row = max(0, r)
            self.cur_col = max(0, c)
            self._ensure_pos()
        elif cmd == "J":  # Erase in Display
            mode = params[0] if params else 0
            if mode == 2:
                self.lines = [[]]
                self.cur_row = 0
                self.cur_col = 0
        elif cmd == "K":  # Erase in Line
            mode = params[0] if params else 0
            self._ensure_pos()
            if mode == 0:
                self.lines[self.cur_row] = self.lines[self.cur_row][: self.cur_col]
            elif mode == 2:
                self.lines[self.cur_row] = []
                self.cur_col = 0
        elif cmd == "m":  # SGR Colors / Style
            if not params:
                params = [0]
            for p in params:
                if p == 0:
                    self.fg = self.theme.fg
                    self.bold = False
                elif p == 1:
                    self.bold = True
                elif p == 22:
                    self.bold = False
                elif p in self.theme.ansi:
                    self.fg = self.theme.ansi[p]
                elif p == 39:
                    self.fg = self.theme.fg

    def snapshot(self) -> Tuple[Tuple[Tuple[str, Tuple[int, int, int], bool], ...], ...]:
        if self.auto_color:
            return tuple(apply_auto_color(row, self.theme) for row in self.lines)
        return tuple(tuple((c.ch, c.fg, c.bold) for c in row) for row in self.lines)


def _get_font_search_dirs() -> List[str]:
    dirs: List[str] = []
    if os.name == "nt":
        windir = os.environ.get("WINDIR") or os.environ.get("SystemRoot") or r"C:\Windows"
        dirs.append(os.path.join(windir, "Fonts"))
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            dirs.append(os.path.join(local_app, "Microsoft", "Windows", "Fonts"))
    elif sys.platform == "darwin":
        dirs.extend([
            "/System/Library/Fonts",
            "/Library/Fonts",
            os.path.expanduser("~/Library/Fonts"),
        ])
    else:
        dirs.extend([
            "/usr/share/fonts",
            "/usr/local/share/fonts",
            os.path.expanduser("~/.local/share/fonts"),
            os.path.expanduser("~/.fonts"),
            "/run/current-system/sw/share/X11/fonts",
            "/var/lib/flatpak/exports/share/fonts",
        ])
    return [d for d in dirs if os.path.isdir(d)]


def find_font(custom_path: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    if custom_path:
        expanded = os.path.expanduser(custom_path)
        if os.path.isfile(expanded):
            return expanded, expanded
        # Search for custom filename inside system font directories
        for base_dir in _get_font_search_dirs():
            for root, _, files in os.walk(base_dir):
                for f in files:
                    if f.lower() == os.path.basename(expanded).lower():
                        found = os.path.join(root, f)
                        return found, found
        # Try resolving font family name via fc-match if available
        if shutil.which("fc-match"):
            try:
                reg = subprocess.check_output(
                    ["fc-match", "-f", "%{file}", f"{custom_path}:style=Regular"],
                    text=True, stderr=subprocess.DEVNULL,
                ).strip()
                bold = subprocess.check_output(
                    ["fc-match", "-f", "%{file}", f"{custom_path}:style=Bold"],
                    text=True, stderr=subprocess.DEVNULL,
                ).strip()
                if reg and os.path.isfile(reg):
                    return reg, (bold if bold and os.path.isfile(bold) else reg)
            except Exception:
                pass
        raise FileNotFoundError(f"Custom font not found: {custom_path}")

    candidates: List[Tuple[str, str]] = []

    if os.name == "nt":
        for fdir in _get_font_search_dirs():
            candidates.extend([
                (os.path.join(fdir, "CascadiaMono.ttf"), os.path.join(fdir, "CascadiaMonoBold.ttf")),
                (os.path.join(fdir, "CascadiaCode.ttf"), os.path.join(fdir, "CascadiaCodeBold.ttf")),
                (os.path.join(fdir, "consola.ttf"), os.path.join(fdir, "consolab.ttf")),
                (os.path.join(fdir, "cour.ttf"), os.path.join(fdir, "courbd.ttf")),
                (os.path.join(fdir, "lucon.ttf"), os.path.join(fdir, "lucon.ttf")),
            ])

    # Common Linux paths across Arch, Debian/Ubuntu, Fedora/RHEL, openSUSE, Alpine, etc.
    candidates.extend([
        ("/usr/share/fonts/TTF/JetBrainsMono-Regular.ttf",
         "/usr/share/fonts/TTF/JetBrainsMono-Bold.ttf"),
        ("/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf",
         "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf"),
        ("/usr/share/fonts/jetbrains-mono-fonts/JetBrainsMono-Regular.ttf",
         "/usr/share/fonts/jetbrains-mono-fonts/JetBrainsMono-Bold.ttf"),
        ("/usr/share/fonts/TTF/DejaVuSansMono.ttf",
         "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"),
        ("/usr/share/fonts/dejavu-sans-mono-fonts/DejaVuSansMono.ttf",
         "/usr/share/fonts/dejavu-sans-mono-fonts/DejaVuSansMono-Bold.ttf"),
        ("/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
         "/usr/share/fonts/dejavu/DejaVuSansMono-Bold.ttf"),
        ("/usr/share/fonts/liberation/LiberationMono-Regular.ttf",
         "/usr/share/fonts/liberation/LiberationMono-Bold.ttf"),
        ("/usr/share/fonts/liberation-mono-fonts/LiberationMono-Regular.ttf",
         "/usr/share/fonts/liberation-mono-fonts/LiberationMono-Bold.ttf"),
        ("/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"),
        ("/usr/share/fonts/truetype/liberation2/LiberationMono-Regular.ttf",
         "/usr/share/fonts/truetype/liberation2/LiberationMono-Bold.ttf"),
        ("/usr/share/fonts/noto/NotoSansMono-Regular.ttf",
         "/usr/share/fonts/noto/NotoSansMono-Bold.ttf"),
        ("/usr/share/fonts/truetype/noto/NotoSansMono-Regular.ttf",
         "/usr/share/fonts/truetype/noto/NotoSansMono-Bold.ttf"),
        ("/usr/share/fonts/google-noto/NotoSansMono-Regular.ttf",
         "/usr/share/fonts/google-noto/NotoSansMono-Bold.ttf"),
        ("/usr/share/fonts/truetype/ubuntu/UbuntuMono-R.ttf",
         "/usr/share/fonts/truetype/ubuntu/UbuntuMono-B.ttf"),
        ("/usr/share/fonts/TTF/UbuntuMono-R.ttf",
         "/usr/share/fonts/TTF/UbuntuMono-B.ttf"),
        ("/usr/share/fonts/TTF/FiraCode-Regular.ttf",
         "/usr/share/fonts/TTF/FiraCode-Bold.ttf"),
        ("/usr/share/fonts/truetype/firacode/FiraCode-Regular.ttf",
         "/usr/share/fonts/truetype/firacode/FiraCode-Bold.ttf"),
        ("/usr/share/fonts/TTF/Hack-Regular.ttf",
         "/usr/share/fonts/TTF/Hack-Bold.ttf"),
        ("/usr/share/fonts/truetype/hack/Hack-Regular.ttf",
         "/usr/share/fonts/truetype/hack/Hack-Bold.ttf"),
        ("/usr/share/fonts/truetype/freefont/FreeMono.ttf",
         "/usr/share/fonts/truetype/freefont/FreeMonoBold.ttf"),
        ("/usr/share/fonts/gnu-free/FreeMono.otf",
         "/usr/share/fonts/gnu-free/FreeMonoBold.otf"),
        ("/usr/share/fonts/Adwaita/AdwaitaMono-Regular.ttf",
         "/usr/share/fonts/Adwaita/AdwaitaMono-Bold.ttf"),
        # macOS
        ("/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/Menlo.ttc"),
        ("/System/Library/Fonts/SFNSMono.ttf", "/System/Library/Fonts/SFNSMono.ttf"),
        ("/System/Library/Fonts/Monaco.ttf", "/System/Library/Fonts/Monaco.ttf"),
        ("/Library/Fonts/Courier New.ttf", "/Library/Fonts/Courier New Bold.ttf"),
    ])

    for reg, bold in candidates:
        if os.path.isfile(reg):
            return reg, (bold if os.path.isfile(bold) else reg)

    # Dynamic Fontconfig fallback (works across virtually all Linux & macOS setups with fontconfig)
    if shutil.which("fc-match"):
        try:
            reg = subprocess.check_output(
                ["fc-match", "-f", "%{file}", "monospace:style=Regular"],
                text=True, stderr=subprocess.DEVNULL,
            ).strip()
            bold = subprocess.check_output(
                ["fc-match", "-f", "%{file}", "monospace:style=Bold"],
                text=True, stderr=subprocess.DEVNULL,
            ).strip()
            if reg and os.path.isfile(reg) and reg.lower().endswith((".ttf", ".otf", ".ttc")):
                return reg, (bold if bold and os.path.isfile(bold) else reg)
        except Exception:
            pass

    # Recursive directory scan across OS font directories for any monospace TTF/OTF/TTC
    preferred_prefixes = (
        "jetbrainsmono", "cascadiamono", "cascadiacode", "consola",
        "dejavusansmono", "liberationmono", "notosansmono", "ubuntumono",
        "firacode", "firamono", "hack", "adwaitamono", "menlo", "monaco",
        "freemono", "droidsansmono", "inconsolata", "sourcecodepro",
        "ibmplexmono", "geistmono", "caskaydiacove", "meslo", "iosevka",
        "cour", "lucon",
    )
    found_regular: List[Tuple[int, str]] = []
    found_bold: Dict[str, str] = {}

    for base_dir in _get_font_search_dirs():
        for root, _, files in os.walk(base_dir):
            for fname in files:
                low = fname.lower()
                if not low.endswith((".ttf", ".otf", ".ttc")):
                    continue
                if "emoji" in low or "symbol" in low or "icons" in low:
                    continue
                is_mono = "mono" in low or any(low.startswith(p) for p in preferred_prefixes)
                if not is_mono:
                    continue
                full_path = os.path.join(root, fname)
                rank = 99
                for idx, pref in enumerate(preferred_prefixes):
                    if pref in low:
                        rank = idx
                        break
                if "italic" in low or "oblique" in low:
                    continue
                if "bold" in low or low in ("consolab.ttf", "courbd.ttf", "ubuntumono-b.ttf"):
                    found_bold[root] = full_path
                else:
                    # Prefer explicit "-Regular" or base filenames over Thin/Light/ExtraBold
                    penalty = 0 if ("regular" in low or "-" not in low) else 50
                    found_regular.append((rank + penalty, full_path))

    if found_regular:
        found_regular.sort(key=lambda item: item[0])
        best_reg = found_regular[0][1]
        best_bold = found_bold.get(os.path.dirname(best_reg), best_reg)
        return best_reg, best_bold

    return None, None


def load_fonts(
    custom_path: Optional[str], font_size: int
) -> Tuple[ImageFont.ImageFont, ImageFont.ImageFont, ImageFont.ImageFont]:
    reg_path, bold_path = find_font(custom_path)
    title_size = max(12, font_size - 3)
    if reg_path:
        try:
            font_reg = ImageFont.truetype(reg_path, font_size)
            font_bold = ImageFont.truetype(bold_path or reg_path, font_size)
            title_font = ImageFont.truetype(reg_path, title_size)
            return font_reg, font_bold, title_font
        except Exception:
            pass
    # Ultimate zero-TTF fallback using Pillow's built-in font
    try:
        font_reg = ImageFont.load_default(size=font_size)
        title_font = ImageFont.load_default(size=title_size)
    except TypeError:
        font_reg = ImageFont.load_default()
        title_font = ImageFont.load_default()
    return font_reg, font_reg, title_font


def render_frame(
    snap,
    theme: Theme,
    width: int,
    height: int,
    title: str,
    font_reg: ImageFont.FreeTypeFont,
    font_bold: ImageFont.FreeTypeFont,
    title_font: ImageFont.FreeTypeFont,
    line_h: int,
) -> Image.Image:
    img = Image.new("RGB", (width, height), theme.bg)
    draw = ImageDraw.Draw(img)

    # Window title bar
    draw.rectangle([0, 0, width, 36], fill=theme.bar)
    draw.ellipse([16, 12, 28, 24], fill=(243, 139, 168))
    draw.ellipse([36, 12, 48, 24], fill=(249, 226, 175))
    draw.ellipse([56, 12, 68, 24], fill=(166, 227, 161))

    tw = draw.textlength(title, font=title_font)
    draw.text(((width - tw) / 2, 10), title, fill=theme.title, font=title_font)

    pad_x, pad_y = 22, 50
    max_lines = max(1, (height - pad_y - 16) // line_h)
    visible = snap[-max_lines:]

    y = pad_y
    for row in visible:
        x = pad_x
        for ch, fg, bold in row:
            f = font_bold if bold else font_reg
            if ch != " ":
                draw.text((x, y), ch, fill=fg, font=f)
            x += f.getlength(ch)
        y += line_h

    return img


_WIN_SHELL_BUILTINS = {
    "dir", "type", "echo", "cls", "ver", "cd", "chdir", "copy",
    "del", "erase", "md", "mkdir", "rd", "rmdir", "ren", "rename",
    "move", "set", "tree", "vol", "path", "date", "time",
}


def _split_cmd(cmd: str) -> List[str]:
    if os.name == "nt":
        parts = shlex.split(cmd, posix=False)
        cleaned = [
            p[1:-1] if len(p) >= 2 and p[0] == p[-1] and p[0] in ('"', "'") else p
            for p in parts
        ]
        if cleaned and cleaned[0].lower() in _WIN_SHELL_BUILTINS:
            return ["cmd.exe", "/c", cmd]
        return cleaned
    return shlex.split(cmd)


def _record_posix_pty(
    cmd: str,
    steps: List[dict],
    cwd: Optional[str],
    max_duration: float,
    term: TerminalEmulator,
    recorded: List[Tuple[float, Tuple]],
    start: float,
    highlight_input: bool,
    effective_input_color: Tuple[int, int, int],
):
    master_fd, slave_fd = pty.openpty()
    if highlight_input and steps and termios is not None:
        try:
            attrs = termios.tcgetattr(slave_fd)
            attrs[3] &= ~termios.ECHO
            termios.tcsetattr(slave_fd, termios.TCSANOW, attrs)
        except Exception:
            pass
    proc = subprocess.Popen(
        _split_cmd(cmd),
        cwd=cwd or os.getcwd(),
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        close_fds=True,
    )
    os.close(slave_fd)

    def drain(timeout=0.12):
        got = False
        end_t = time.time() + timeout
        while time.time() < end_t:
            r, _, _ = select.select([master_fd], [], [], 0.03)
            if r:
                try:
                    data = os.read(master_fd, 4096).decode("utf-8", errors="replace")
                    if not data:
                        break
                    term.feed(data)
                    got = True
                    end_t = time.time() + 0.04
                except OSError:
                    break
        if got:
            snap = term.snapshot()
            if not recorded or recorded[-1][1] != snap:
                recorded.append((time.time() - start, snap))

    drain(0.35)

    for step in steps:
        if proc.poll() is not None or (time.time() - start) >= max_duration:
            break
        text = step.get("send")
        wait_after = float(step.get("wait", 0.5))
        if text is not None:
            if highlight_input:
                term.feed_input(text + "\r\n", effective_input_color, bold=True)
                snap = term.snapshot()
                if not recorded or recorded[-1][1] != snap:
                    recorded.append((time.time() - start, snap))
            os.write(master_fd, (text + "\n").encode("utf-8"))
        until = time.time() + wait_after
        while time.time() < until and proc.poll() is None:
            drain(0.08)

    while proc.poll() is None and (time.time() - start) < max_duration:
        drain(0.1)

    drain(0.15)
    try:
        os.close(master_fd)
    except OSError:
        pass
    if proc.poll() is None:
        proc.terminate()


def _record_threaded_pipes(
    cmd: str,
    steps: List[dict],
    cwd: Optional[str],
    max_duration: float,
    term: TerminalEmulator,
    recorded: List[Tuple[float, Tuple]],
    start: float,
    highlight_input: bool,
    effective_input_color: Tuple[int, int, int],
):
    env = os.environ.copy()
    env.setdefault("PYTHONUNBUFFERED", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")

    args_list = _split_cmd(cmd)
    use_shell = False
    if os.name == "nt" and args_list and args_list[0].lower().endswith((".bat", ".cmd")):
        use_shell = True

    try:
        proc = subprocess.Popen(
            cmd if use_shell else args_list,
            cwd=cwd or os.getcwd(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env=env,
            shell=use_shell,
            bufsize=0,
        )
    except FileNotFoundError:
        if os.name == "nt":
            proc = subprocess.Popen(
                cmd,
                cwd=cwd or os.getcwd(),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=env,
                shell=True,
                bufsize=0,
            )
        else:
            raise

    out_queue: "queue.Queue[Optional[bytes]]" = queue.Queue()

    def _reader():
        stream = proc.stdout
        if stream is None:
            out_queue.put(None)
            return
        try:
            while True:
                chunk = os.read(stream.fileno(), 4096)
                if not chunk:
                    break
                out_queue.put(chunk)
        except Exception:
            pass
        finally:
            out_queue.put(None)

    reader_thread = threading.Thread(target=_reader, daemon=True)
    reader_thread.start()
    eof_reached = False

    def drain(timeout=0.12):
        nonlocal eof_reached
        got = False
        end_t = time.time() + timeout
        while time.time() < end_t and not eof_reached:
            try:
                chunk = out_queue.get(timeout=0.03)
                if chunk is None:
                    eof_reached = True
                    break
                data = chunk.decode("utf-8", errors="replace")
                term.feed(data)
                got = True
                end_t = time.time() + 0.04
            except queue.Empty:
                pass
        if got:
            snap = term.snapshot()
            if not recorded or recorded[-1][1] != snap:
                recorded.append((time.time() - start, snap))

    drain(0.35)

    for step in steps:
        if (proc.poll() is not None and eof_reached) or (time.time() - start) >= max_duration:
            break
        text = step.get("send")
        wait_after = float(step.get("wait", 0.5))
        if text is not None:
            if highlight_input:
                term.feed_input(text + "\r\n", effective_input_color, bold=True)
                snap = term.snapshot()
                if not recorded or recorded[-1][1] != snap:
                    recorded.append((time.time() - start, snap))
            if proc.stdin is not None:
                try:
                    proc.stdin.write((text + "\n").encode("utf-8"))
                    proc.stdin.flush()
                except OSError:
                    pass
        until = time.time() + wait_after
        while time.time() < until and (proc.poll() is None or not eof_reached):
            drain(0.08)

    while (proc.poll() is None or not eof_reached) and (time.time() - start) < max_duration:
        drain(0.1)

    drain(0.15)
    if proc.poll() is None:
        proc.terminate()


def record_cli(
    cmd: str,
    steps: List[dict],
    cwd: Optional[str],
    max_duration: float,
    theme: Theme,
    show_cmd: bool = False,
    prompt: str = "$ ",
    highlight_input: bool = True,
    input_color: Optional[Tuple[int, int, int]] = None,
    auto_color: bool = True,
    force_pipes: bool = False,
):
    term = TerminalEmulator(theme=theme, auto_color=auto_color)
    recorded: List[Tuple[float, Tuple]] = []  # (timestamp, snapshot)
    start = time.time()
    effective_input_color = input_color or theme.ansi[36]

    if show_cmd:
        term.feed(f"\x1b[1;32m{prompt}\x1b[0m")
        if auto_color:
            term.feed_command(cmd, effective_input_color)
        elif highlight_input:
            term.feed_input(f"{cmd}\r\n", effective_input_color, bold=True)
        else:
            term.feed(f"{cmd}\r\n")
        recorded.append((0.0, term.snapshot()))
        start = time.time() - 0.6

    if HAS_PTY and not force_pipes and os.name != "nt":
        _record_posix_pty(
            cmd, steps, cwd, max_duration, term, recorded, start,
            highlight_input, effective_input_color,
        )
    else:
        _record_threaded_pipes(
            cmd, steps, cwd, max_duration, term, recorded, start,
            highlight_input, effective_input_color,
        )

    return recorded


def main():
    parser = argparse.ArgumentParser(description="Generate an animated GIF from any CLI project.")
    parser.add_argument("--cmd", help="Command to run (e.g. './app')")
    parser.add_argument("--steps", help="JSON file with steps: [{'send': '1', 'wait': 0.6}, ...]")
    parser.add_argument("--cwd", help="Working directory for the command")
    parser.add_argument("--out", default="demo.gif", help="Output GIF file path")
    parser.add_argument("--title", help="Window title bar text")
    parser.add_argument(
        "--theme",
        default=DEFAULT_THEME,
        choices=sorted(THEMES.keys()),
        help=f"Color theme (default: {DEFAULT_THEME})",
    )
    parser.add_argument("--list-themes", action="store_true", help="List available themes and exit")
    parser.add_argument(
        "--show-cmd",
        action="store_true",
        help="Show the executed command with a shell prompt at the start of the GIF",
    )
    parser.add_argument("--prompt", default="$ ", help="Shell prompt prefix used with --show-cmd (default: '$ ')")
    parser.add_argument(
        "--no-highlight-input",
        action="store_true",
        help="Disable distinct color highlighting for user input (enabled by default)",
    )
    parser.add_argument(
        "--input-color",
        default="cyan",
        help="Color for highlighted user input: cyan, yellow, green, blue, magenta, red, or #RRGGBB (default: cyan)",
    )
    parser.add_argument(
        "--no-auto-color",
        action="store_true",
        help="Disable automatic semantic color highlighting for plain-text output (enabled by default)",
    )
    parser.add_argument("--width", type=int, default=760)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--font-size", type=int, default=16)
    parser.add_argument("--font", help="Path to a monospace .ttf/.ttc font")
    parser.add_argument("--max-duration", type=float, default=15.0, help="Max recording duration (s)")
    parser.add_argument("--end-pause", type=int, default=2200, help="Last frame pause (ms)")
    parser.add_argument(
        "--speed",
        type=float,
        default=0.6,
        help="Playback speed multiplier (< 1.0 slower, > 1.0 faster; default: 0.6)",
    )
    args = parser.parse_args()

    if args.list_themes:
        print("Available themes:")
        for name in sorted(THEMES.keys()):
            suffix = " (default)" if name == DEFAULT_THEME else ""
            print(f"  - {name}{suffix}")
        return

    if not args.cmd:
        parser.error("--cmd is required unless --list-themes is specified")
    if args.speed <= 0:
        parser.error("--speed must be greater than 0")

    theme = THEMES[args.theme]
    try:
        input_color = resolve_input_color(args.input_color, theme)
    except ValueError as e:
        parser.error(str(e))

    steps = []
    if args.steps:
        with open(args.steps, "r", encoding="utf-8") as f:
            steps = json.load(f)

    font_reg, font_bold, title_font = load_fonts(args.font, args.font_size)
    line_h = int(args.font_size * 1.38)
    cmd_parts = _split_cmd(args.cmd)
    cmd_name = os.path.basename(cmd_parts[0]) if cmd_parts else "Terminal"
    title = args.title or f"{cmd_name} — Terminal"

    recorded = record_cli(
        args.cmd,
        steps,
        args.cwd,
        args.max_duration,
        theme,
        show_cmd=args.show_cmd,
        prompt=args.prompt,
        highlight_input=not args.no_highlight_input,
        input_color=input_color,
        auto_color=not args.no_auto_color,
    )
    if not recorded:
        raise RuntimeError("No output was captured from the command.")

    frames = []
    durations = []
    min_frame_ms = max(40, int(120 / args.speed))
    max_frame_ms = max(2000, int(2400 / args.speed))
    for idx, (ts, snap) in enumerate(recorded):
        frames.append(
            render_frame(snap, theme, args.width, args.height, title, font_reg, font_bold, title_font, line_h)
        )
        if idx + 1 < len(recorded):
            delta_ms = int((recorded[idx + 1][0] - ts) * 1000 / args.speed)
            durations.append(max(min_frame_ms, min(delta_ms, max_frame_ms)))
        else:
            durations.append(args.end_pause)

    frames[0].save(
        args.out,
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    print(f"GIF saved to {args.out} ({len(frames)} frames)")


if __name__ == "__main__":
    main()
