# cli2gif

Turn any CLI program (interactive or non-interactive) into a crisp, terminal-style animated GIF — using only Python and `Pillow`.

---

## Demo

![cli2gif Demo](demo.gif)

*Example generated with `cli2gif` itself:*
```bash
python3 cli2gif.py --cmd "python3 cli2gif.py --list-themes" --show-cmd --speed 1.0 --title "cli2gif — Themes" --out demo.gif
```

---

## Features

- **Real PTY capture:** runs your command inside a pseudo-terminal (`pty`) so prompts, line buffering, and escape sequences behave like a real terminal.
- **Lightweight ANSI/VT100 emulation:** supports carriage returns (`\r` for progress bars), cursor movement (`\x1b[<N>A`, `\x1b[H`, etc.), screen/line clearing (`\x1b[2J`, `\x1b[K`), and ANSI colors & bold text.
- **Interactive automation:** feed timed inputs via a JSON `steps.json` file.
- **Distinct input highlighting:** highlights user input (interactive steps and `--show-cmd`) in a distinct color from program output by default (customizable via `--input-color` or disabled via `--no-highlight-input`).
- **Automatic semantic coloring:** highlights plain-text CLI output (labels, numbers, dates, percentages, filenames, menu indices, status keywords, tree connectors, and `--show-cmd` tokens) using the active theme's ANSI palette by default while preserving explicit ANSI escapes (`--no-auto-color` to disable).
- **Real-time pacing:** preserves natural delays between outputs and skips duplicate frames to keep GIF sizes small.
- **9 built-in open-source themes:** `catppuccin-mocha` (default), `dracula`, `gruvbox-dark`, `monokai`, `nord`, `one-dark`, `solarized-dark`, `solarized-light`, and `tokyo-night`.

---

## Requirements

- **OS:** Linux or macOS *(uses Python's built-in `pty` module)*
- **Python:** 3.8+
- **Dependency:** `Pillow`

Install `Pillow`:
```bash
pip install pillow
```

---

## Quick Start

### 1. Non-interactive CLI
For scripts or tools that print output (including progress bars, spinners, or colored logs) and exit on their own:
```bash
python3 cli2gif.py --cmd "python3 my_script.py --verbose" --out demo.gif
```

### 2. Interactive CLI (with `steps.json`)
Create a `steps.json` file listing each input to type (`send`) and how many seconds to wait afterward (`wait`):

```json
[
  {"send": "1", "wait": 0.5},
  {"send": "9x15.txt", "wait": 0.5},
  {"send": "2", "wait": 0.5},
  {"send": "3", "wait": 5.0},
  {"send": "-1", "wait": 0.5}
]
```

Run `cli2gif.py` pointing to your executable and `steps.json`:
```bash
python3 cli2gif.py \
  --cmd "./GameOfLife.exe" \
  --steps steps.json \
  --cwd /path/to/project \
  --title "GameOfLife.exe — Terminal" \
  --out demo.gif
```

### 3. Recording `cli2gif` itself
You can generate the `demo.gif` shown above by running:
```bash
python3 cli2gif.py --cmd "python3 cli2gif.py --list-themes" --show-cmd --speed 1.0 --title "cli2gif — Themes" --out demo.gif
```

---

## More Examples

### Interactive C Program — Game of Life (`Examples/game_of_life.gif`)
Recording an interactive menu-driven C program (`GameOfLife.exe`) using `steps.json`:

![Game of Life CLI Example](Examples/game_of_life.gif)

```bash
python3 cli2gif.py \
  --cmd "./GameOfLife.exe" \
  --steps steps.json \
  --cwd "/path/to/PROG2 - Jogo_Da_Vida" \
  --title "GameOfLife.exe — Terminal" \
  --theme monokai \
  --speed 1.0 \
  --out Examples/game_of_life.gif
```

### B+ Tree Human Resources Manager (`Examples/bplus_hrm.gif`)
Recording an interactive B+ Tree database CLI (`HRMSystem.exe`) with employee lookup and tree structure visualization in `tokyo-night`:

![B+ Tree HRM Example](Examples/bplus_hrm.gif)

```bash
python3 cli2gif.py \
  --cmd "./HRMSystem.exe" \
  --steps steps_bplus.json \
  --cwd /path/to/BPlusTree-HRM \
  --title "HRMSystem.exe — B+ Tree HRM" \
  --theme tokyo-night \
  --width 900 \
  --height 540 \
  --font-size 14 \
  --out Examples/bplus_hrm.gif
```

### Huffman File Compressor (`Examples/huffman.gif`)
Recording a Huffman compression/decompression CLI (`Huffman.exe`) showing file compression, ASCII frequency table, and decompression in `one-dark`:

![Huffman File Compressor Example](Examples/huffman.gif)

```bash
python3 cli2gif.py \
  --cmd "./Huffman.exe" \
  --steps steps_huffman.json \
  --cwd /path/to/File-compressor \
  --title "Huffman.exe — File Compressor" \
  --theme one-dark \
  --width 820 \
  --height 500 \
  --font-size 15 \
  --out Examples/huffman.gif
```

### Progress Bar / Carriage Return (`\r`)
`cli2gif` handles `\r` overwrites natively, making it ideal for progress bars and spinners:

![Progress Bar Example](Examples/progress.gif)

```bash
python3 cli2gif.py \
  --cmd "python3 -c \"import time; [print(f'\\rProgress: {i*10}%', end='', flush=True) or time.sleep(0.2) for i in range(11)]; print()\"" \
  --show-cmd \
  --theme gruvbox-dark \
  --speed 1.0 \
  --out Examples/progress.gif
```

### Colored Git History with Custom Prompt
Capture ANSI-colored output with a custom shell prompt:

![Git History Example](Examples/git_log.gif)

```bash
python3 cli2gif.py \
  --cmd "git log --oneline -n 8 --color=always" \
  --show-cmd \
  --prompt "dev@linux:~/repo$ " \
  --theme nord \
  --speed 1.0 \
  --title "Git History" \
  --out Examples/git_log.gif
```

### CLI Help in Dracula Theme
Adjust `--width`, `--height`, and `--font-size` for wider help text or tables:

![Help Output in Dracula Theme](Examples/help_dracula.gif)

```bash
python3 cli2gif.py \
  --cmd "python3 cli2gif.py --help" \
  --show-cmd \
  --theme dracula \
  --speed 1.0 \
  --width 860 \
  --height 520 \
  --font-size 14 \
  --title "cli2gif — Help" \
  --out Examples/help_dracula.gif
```

---

## Themes

List all available themes:
```bash
python3 cli2gif.py --list-themes
```

Apply a theme with `--theme`:
```bash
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

---

## CLI Options

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--cmd` | *(required\*)* | Command to execute (e.g. `"./app --help"`). |
| `--steps` | `None` | Path to a JSON file containing `{"send": "...", "wait": 0.5}` steps. |
| `--cwd` | Current directory | Working directory where the command will run. |
| `--out` | `demo.gif` | Output GIF file path. |
| `--title` | `<binary> — Terminal` | Text displayed in the terminal window title bar. |
| `--theme` | `catppuccin-mocha` | Color theme for the terminal window and ANSI palette. |
| `--list-themes` | `False` | List all available built-in themes and exit. |
| `--show-cmd` | `False` | Show the executed command at the top of the terminal before its output. |
| `--prompt` | `"$ "` | Shell prompt prefix displayed before the command when `--show-cmd` is enabled. |
| `--input-color` | `cyan` | Color for highlighted user input (`cyan`, `yellow`, `green`, `blue`, `magenta`, `red`, or `#RRGGBB`). |
| `--no-highlight-input` | `False` | Disable distinct color highlighting for user input. |
| `--no-auto-color` | `False` | Disable automatic semantic color highlighting for plain-text output. |
| `--width` | `760` | GIF width in pixels. |
| `--height` | `480` | GIF height in pixels. |
| `--font-size` | `16` | Monospace font size in pixels. |
| `--font` | Auto-detected | Custom path to a `.ttf` or `.ttc` monospace font. |
| `--max-duration` | `15.0` | Maximum recording duration in seconds. |
| `--speed` | `0.6` | Playback speed multiplier (`< 1.0` slower, `> 1.0` faster). |
| `--end-pause` | `2200` | Pause duration on the final frame in milliseconds. |

*\*`--cmd` is not required when using `--list-themes`.*

---

## Tips

- **Longer animations:** increase `--max-duration` (e.g., `--max-duration 30`) if your CLI takes more than 15 seconds to finish.
- **Custom font:** if auto-detection doesn't find a monospace font on your system, pass `--font /path/to/YourFont.ttf`.
- **Window sizing:** adjust `--width`, `--height`, and `--font-size` so wide tables or ASCII art fit without wrapping.
