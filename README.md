# MD to PDF - VS Code Extension

Convert Markdown files to beautifully formatted PDF documents directly from VS Code.

## Features

- **Right-click conversion** — right-click any `.md` file in the explorer or editor
- **Title bar button** — click the PDF icon when editing Markdown
- **Progress notification** — shows conversion progress
- **Open PDF** — option to open the generated PDF immediately

## Requirements

- **Python 3** installed and available in PATH (`py` on Windows, `python3` on Linux/Mac)
- **fpdf2** Python package: `pip install fpdf2`

### Optional (extra features)

- **SVG images**: install `cairosvg` for SVG rasterization
   - `pip install cairosvg`
- **Mermaid diagrams**: install Mermaid CLI (or have `npx` available)
   - `npm install -g @mermaid-js/mermaid-cli`

### Fonts (system)

The extension uses system fonts automatically:

| OS      | Sans-serif          | Monospace          |
|---------|---------------------|--------------------|
| Windows | Arial               | Consolas           |
| macOS   | Arial / Helvetica   | Courier New        |
| Linux   | Liberation Sans / DejaVu Sans | Liberation Mono / DejaVu Sans Mono |

On Linux, install fonts if needed:
```bash
# Debian/Ubuntu
sudo apt install fonts-liberation fonts-dejavu-core

# Fedora
sudo dnf install liberation-sans-fonts dejavu-sans-fonts
```

## Installation

1. Open VS Code
2. Go to Extensions (`Ctrl+Shift+X`)
3. Click `...` → **Install from VSIX...**
4. Select the `.vsix` file

## Usage

1. Open a Markdown file
2. Either:
   - Right-click → **Convert MD to PDF**
   - Click the PDF icon in the title bar
3. PDF will be saved next to the `.md` file

## Settings

Open VS Code Settings and search for "MD to PDF":

- **Keep blocks together**: keep paragraphs, quotes, code blocks, and tables on one page when they fit
- **Font scale preset**: small / normal / large / custom
- **Font scale**: used when preset is custom
- **Page breaks**: enable or disable `<div style="page-break-...">` and `\newpage`
- **Quote bar**: show or hide the vertical bar in blockquotes
- **Code block background**: toggle dark code block background
- **Image sizing**: max width (mm) and fallback DPI for images without metadata
   - **Max width (mm)**: caps how wide an image can be on the page (A4 content width is 170mm; bigger images scale down)
   - **DPI fallback**: assumed DPI when missing; higher = smaller image, lower = larger image. (96 DPI = Windows screenshot, 150 DPI = default, 300 DPI = print quality)
- **Custom font paths**: optional paths to regular/bold/italic/mono fonts

Keybindings are managed in **Keyboard Shortcuts** for the command `md-to-pdf.convert`.

## Tests

Run the test suite with Python's built-in test runner:

```bash
python -m unittest -v
```
