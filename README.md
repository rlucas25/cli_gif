# cli2gif

Generic Python tool to record any CLI program (interactive or non-interactive) into a clean, dark-themed terminal GIF.

---

## Features

- **Pseudo-terminal (`pty`) capture:** runs your CLI in a real PTY so output buffering, prompts, and ANSI escape sequences behave like a real terminal.
- **Lightweight ANSI/VT100 emulation:** supports carriage returns (`\r` for progress bars), cursor movement (`\x1b[<N>A`, `\x1b[H`, etc.), screen/line clearing (`\x1b[2J`, `\x1b[K`), and ANSI SGR colors & bold text.
- **Interactive automation:** feed timed inputs via a simple JSON steps file.
- **Real-time frame pacing:** preserves natural delays between outputs and deduplicates unchanged frames.
- **Built-in open-source themes:** ships with 9 classic terminal themes (`catppuccin-mocha` as default, `dracula`, `nord`, `gruvbox-dark`, `solarized-dark`, `solarized-light`, `tokyo-night`, `one-dark`, and `monokai`).

---

## Requirements

- Python 3.8+
- `Pillow`
- Linux or macOS (uses `pty` from the Python standard library)

Install `Pillow`:
```bash
pip install pillow
```

---

## Usage

### 1. Non-interactive CLI
For programs that run, print output (including animations or progress bars), and exit on their own:
```bash
python3 cli2gif.py --cmd "python3 my_script.py --flag" --out demo.gif
```

### 2. Interactive CLI
Create a `steps.json` file with the inputs to send and how long (in seconds) to wait after each input:
```json
[
  {"send": "1", "wait": 0.5},
  {"send": "9x15.txt", "wait": 0.5},
  {"send": "2", "wait": 0.5},
  {"send": "3", "wait": 5.0},
  {"send": "-1", "wait": 0.5}
]
```

Then run:
```bash
python3 cli2gif.py --cmd "./GameOfLife.exe" --steps steps.json --out demo.gif
```

---

## CLI Options

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--cmd` | *(required)* | Command to execute (e.g. `"./app --help"`). |
| `--steps` | `None` | Path to a JSON file containing interactive `{"send": "...", "wait": 0.5}` steps. |
| `--cwd` | Current directory | Working directory where the command will run. |
| `--out` | `demo.gif` | Output GIF file path. |
| `--title` | `<binary> — Terminal` | Text displayed in the terminal window title bar. |
| `--theme` | `catppuccin-mocha` | Color theme for the terminal window and ANSI palette. |
| `--list-themes` | `False` | List all available built-in themes and exit. |
| `--width` | `760` | GIF width in pixels. |
| `--height` | `480` | GIF height in pixels. |
| `--font-size` | `16` | Monospace font size in pixels. |
| `--font` | Auto-detected | Custom path to a `.ttf` or `.ttc` monospace font. |
| `--max-duration` | `15.0` | Maximum recording duration in seconds. |
| `--end-pause` | `1400` | Pause duration on the final frame in milliseconds. |

---

## Themes

The default theme is `catppuccin-mocha`. You can list all available themes or select one with `--theme`:

```bash
python3 cli2gif.py --list-themes
python3 cli2gif.py --cmd "python3 my_script.py" --theme dracula --out demo.gif
```

Available themes:
- `catppuccin-mocha` *(default)*
- `dracula`
- `gruvbox-dark`
- `monokai`
- `nord`
- `one-dark`
- `solarized-dark`
- `solarized-light`
- `tokyo-night`
