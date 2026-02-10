from fpdf import FPDF
from PIL import Image as PILImage
import json
import sys
import os
import re
import platform
import tempfile
import subprocess
import shutil


def find_font(names_by_os):
    """Find an available font file across platforms."""
    system = platform.system()
    candidates = names_by_os.get(system, [])
    # Add common fallbacks
    if system == 'Linux':
        candidates += names_by_os.get('Linux_fallback', [])
    for path in candidates:
        expanded = os.path.expanduser(path)
        if os.path.exists(expanded):
            return expanded
    return None


# Font search paths per platform
FONT_REGULAR = {
    'Windows': [
        r'C:\Windows\Fonts\arial.ttf',
    ],
    'Darwin': [
        '/Library/Fonts/Arial.ttf',
        '/System/Library/Fonts/Supplemental/Arial.ttf',
        '/System/Library/Fonts/Helvetica.ttc',
    ],
    'Linux': [
        '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
        '/usr/share/fonts/TTF/DejaVuSans.ttf',
        '/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf',
        '~/.local/share/fonts/DejaVuSans.ttf',
    ],
}

FONT_BOLD = {
    'Windows': [
        r'C:\Windows\Fonts\arialbd.ttf',
    ],
    'Darwin': [
        '/Library/Fonts/Arial Bold.ttf',
        '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
    ],
    'Linux': [
        '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
        '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf',
        '/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf',
        '~/.local/share/fonts/DejaVuSans-Bold.ttf',
    ],
}

FONT_ITALIC = {
    'Windows': [
        r'C:\Windows\Fonts\ariali.ttf',
    ],
    'Darwin': [
        '/Library/Fonts/Arial Italic.ttf',
        '/System/Library/Fonts/Supplemental/Arial Italic.ttf',
    ],
    'Linux': [
        '/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf',
        '/usr/share/fonts/TTF/DejaVuSans-Oblique.ttf',
        '/usr/share/fonts/liberation-sans/LiberationSans-Italic.ttf',
        '~/.local/share/fonts/DejaVuSans-Oblique.ttf',
    ],
}

FONT_MONO = {
    'Windows': [
        r'C:\Windows\Fonts\consola.ttf',
    ],
    'Darwin': [
        '/Library/Fonts/Courier New.ttf',
        '/System/Library/Fonts/Supplemental/Courier New.ttf',
        '/System/Library/Fonts/Monaco.ttf',
        '/System/Library/Fonts/SFMono-Regular.otf',
    ],
    'Linux': [
        '/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',
        '/usr/share/fonts/TTF/DejaVuSansMono.ttf',
        '/usr/share/fonts/liberation-mono/LiberationMono-Regular.ttf',
        '~/.local/share/fonts/DejaVuSansMono.ttf',
    ],
}

FONT_MONO_BOLD = {
    'Windows': [
        r'C:\Windows\Fonts\consolab.ttf',
    ],
    'Darwin': [
        '/Library/Fonts/Courier New Bold.ttf',
        '/System/Library/Fonts/Supplemental/Courier New Bold.ttf',
    ],
    'Linux': [
        '/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf',
        '/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf',
        '/usr/share/fonts/liberation-mono/LiberationMono-Bold.ttf',
        '~/.local/share/fonts/DejaVuSansMono-Bold.ttf',
    ],
}


class MarkdownPDF(FPDF):
    def __init__(self, config=None):
        super().__init__()
        self.config = config or {}
        self.scale = self._resolve_scale(self.config)
        self.add_page()
        self.set_auto_page_break(auto=True, margin=20)
        self.set_margins(20, 20, 20)
        self.max_image_width = float(self.config.get('imageMaxWidthMm', 170))
        self.image_dpi_fallback = int(self.config.get('imageDpiFallback', 150))
        self.quote_bar_enabled = bool(self.config.get('quoteBar', True))
        self.code_block_background = bool(self.config.get('codeBlockBackground', True))
        self.keep_blocks_together = bool(self.config.get('keepBlocksTogether', True))

        # Load fonts cross-platform
        regular = self._choose_font(self.config.get('fontRegularPath'), FONT_REGULAR)
        bold = self._choose_font(self.config.get('fontBoldPath'), FONT_BOLD)
        italic = self._choose_font(self.config.get('fontItalicPath'), FONT_ITALIC)
        mono = self._choose_font(self.config.get('fontMonoPath'), FONT_MONO)
        mono_bold = self._choose_font(self.config.get('fontMonoBoldPath'), FONT_MONO_BOLD)

        if not regular or not bold or not italic:
            print("WARNING: Could not find sans-serif fonts. Install Liberation Sans or DejaVu Sans.")
            print(f"  Platform: {platform.system()}")
            sys.exit(1)
        if not mono:
            print("WARNING: Could not find monospace font. Install Liberation Mono or DejaVu Sans Mono.")
            sys.exit(1)

        self.add_font('DejaVu', '', regular)
        self.add_font('DejaVu', 'B', bold)
        self.add_font('DejaVu', 'I', italic)
        self.add_font('Mono', '', mono)
        if mono_bold:
            self.add_font('Mono', 'B', mono_bold)
        else:
            self.add_font('Mono', 'B', mono)  # fallback to regular mono

    def _resolve_scale(self, config):
        preset = (config.get('fontScalePreset') or 'normal').lower()
        preset_map = {'small': 0.9, 'normal': 1.0, 'large': 1.1}
        if preset in preset_map:
            scale = preset_map[preset]
        else:
            scale = config.get('fontScale', 1.0)
        try:
            scale = float(scale)
        except (TypeError, ValueError):
            scale = 1.0
        return max(0.6, min(1.6, scale))

    def _choose_font(self, custom_path, names_by_os):
        if custom_path and os.path.exists(custom_path):
            return custom_path
        return find_font(names_by_os)

    def _s(self, value):
        return value * self.scale

    def _page_content_height(self):
        return self.h - self.t_margin - self.b_margin

    def _ensure_keep_together(self, block_h):
        if not self.keep_blocks_together:
            return
        if block_h <= self._page_content_height() and self.get_y() + block_h > self.h - self.b_margin:
            self.add_page()

    def _wrap_lines(self, text, max_width):
        lines = []
        for raw_line in text.split('\n'):
            if raw_line == '':
                lines.append('')
                continue
            words = raw_line.split(' ')
            current = ''
            for word in words:
                candidate = word if not current else f"{current} {word}"
                if self.get_string_width(candidate) <= max_width or not current:
                    current = candidate
                else:
                    lines.append(current)
                    current = word
            lines.append(current)
        return lines

    def header(self):
        pass

    def footer(self):
        self.set_y(-15)
        self.set_font('DejaVu', 'I', self._s(8))
        self.set_text_color(128)
        self.cell(0, self._s(10), f'Strona {self.page_no()}/{{nb}}', align='C')

    def _heading_height(self, text, font_name, style, size, line_h):
        """Estimate the height a heading will occupy."""
        self.set_font(font_name, style, self._s(size))
        content_w = self.w - self.l_margin - self.r_margin
        str_w = self.get_string_width(text)
        num_lines = max(1, int(str_w / content_w) + 1)
        line_h = self._s(line_h)
        return num_lines * line_h + self._s(4)

    def write_title(self, text):
        h = self._heading_height(text, 'DejaVu', 'B', 18, 12) + self._s(6)
        if self.get_y() + h > self.h - self.b_margin:
            self.add_page()
        self.set_font('DejaVu', 'B', self._s(18))
        self.set_text_color(26, 26, 46)
        self.multi_cell(0, self._s(12), text)
        self.set_draw_color(22, 33, 62)
        self.set_line_width(0.5)
        self.line(20, self.get_y(), 190, self.get_y())
        self.ln(self._s(6))

    def write_h2(self, text):
        h = self._heading_height(text, 'DejaVu', 'B', 14, 10) + self._s(7)
        if self.get_y() + h > self.h - self.b_margin:
            self.add_page()
        self.ln(self._s(4))
        self.set_font('DejaVu', 'B', self._s(14))
        self.set_text_color(22, 33, 62)
        self.multi_cell(0, self._s(10), text)
        self.set_draw_color(200, 200, 200)
        self.set_line_width(0.3)
        self.line(20, self.get_y(), 190, self.get_y())
        self.ln(self._s(3))

    def write_h3(self, text):
        h = self._heading_height(text, 'DejaVu', 'B', 12, 9) + self._s(5)
        if self.get_y() + h > self.h - self.b_margin:
            self.add_page()
        self.ln(self._s(3))
        self.set_font('DejaVu', 'B', self._s(12))
        self.set_text_color(15, 52, 96)
        self.multi_cell(0, self._s(9), text)
        self.ln(self._s(2))

    def write_h4(self, text):
        h = self._heading_height(text, 'DejaVu', 'B', 11, 8) + self._s(3)
        if self.get_y() + h > self.h - self.b_margin:
            self.add_page()
        self.ln(self._s(2))
        self.set_font('DejaVu', 'B', self._s(11))
        self.set_text_color(34, 34, 34)
        self.multi_cell(0, self._s(8), text)
        self.ln(self._s(1))

    def write_paragraph(self, text):
        block_h = self.paragraph_height(text)
        self._ensure_keep_together(block_h)
        self.set_font('DejaVu', '', self._s(10))
        self.set_text_color(34, 34, 34)
        text = self.handle_inline_formatting(text)
        self.multi_cell(0, self._s(6), text)
        self.ln(self._s(2))

    def handle_inline_formatting(self, text):
        text = re.sub(r'`([^`]+)`', r'\1', text)
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
        text = re.sub(r'\*([^*]+)\*', r'\1', text)
        return text

    def paragraph_height(self, text):
        self.set_font('DejaVu', '', self._s(10))
        line_h = self._s(6)
        content_w = self.w - self.l_margin - self.r_margin
        text = self.handle_inline_formatting(text)
        lines = self._wrap_lines(text, content_w)
        return len(lines) * line_h + self._s(2)

    def code_block_height(self, code):
        """Calculate the height a code block will take."""
        lines = code.strip().split('\n')
        return len(lines) * self._s(5) + self._s(6)

    def write_code_block(self, code, skip_page_check=False):
        self.set_font('Mono', '', self._s(8))
        line_h = self._s(5)
        lines = code.strip().split('\n')
        block_h = len(lines) * line_h + self._s(6)
        if not self.keep_blocks_together:
            self._write_code_block_split(lines, line_h)
            return
        if not skip_page_check:
            self._ensure_keep_together(block_h)
        start_y = self.get_y()
        if self.code_block_background:
            self.set_fill_color(40, 42, 54)
            self.set_text_color(205, 214, 244)
            self.rect(20, start_y, 170, block_h, 'F')
        else:
            self.set_text_color(34, 34, 34)
        self.set_y(start_y + self._s(3))
        for line in lines:
            self.set_x(23)
            self.cell(164, line_h, line, new_x="LMARGIN", new_y="NEXT")
        self.set_y(start_y + block_h + self._s(3))
        self.set_text_color(34, 34, 34)

    def _write_code_block_split(self, lines, line_h):
        pad = self._s(3)
        idx = 0
        while idx < len(lines):
            start_y = self.get_y()
            min_h = pad + line_h + pad
            if start_y + min_h > self.h - self.b_margin:
                self.add_page()
                start_y = self.get_y()
            avail = self.h - self.b_margin - start_y
            max_lines = max(1, int((avail - 2 * pad) // line_h))
            chunk = lines[idx:idx + max_lines]
            chunk_h = len(chunk) * line_h + 2 * pad
            if self.code_block_background:
                self.set_fill_color(40, 42, 54)
                self.set_text_color(205, 214, 244)
                self.rect(20, start_y, 170, chunk_h, 'F')
            else:
                self.set_text_color(34, 34, 34)
            self.set_y(start_y + pad)
            for line in chunk:
                self.set_x(23)
                self.cell(164, line_h, line, new_x="LMARGIN", new_y="NEXT")
            self.set_y(start_y + chunk_h + pad)
            idx += len(chunk)
            if idx < len(lines):
                self.add_page()
        self.set_text_color(34, 34, 34)
        self.ln(self._s(3))

    def write_blockquote(self, text):
        block_h = self.blockquote_height(text)
        self._ensure_keep_together(block_h)
        self.set_font('DejaVu', 'I', self._s(10))
        self.set_text_color(85, 85, 85)
        line_h = self._s(6)
        spacer = self._s(4)
        bq_lines = text.split('\n')
        for bq_line in bq_lines:
            if not bq_line.strip():
                # Empty blockquote line — render as a small spacer with bar
                start_y = self.get_y()
                start_page = self.page
                self.ln(spacer)
                end_y = self.get_y()
                if self.quote_bar_enabled and self.page == start_page:
                    self.set_draw_color(22, 33, 62)
                    self.set_line_width(1)
                    self.line(22, start_y, 22, end_y)
                    self.set_line_width(0.3)
                continue
            start_y = self.get_y()
            start_page = self.page
            self.set_x(28)
            self.multi_cell(155, line_h, self.handle_inline_formatting(bq_line))
            end_y = self.get_y()
            if self.quote_bar_enabled:
                self.set_draw_color(22, 33, 62)
                self.set_line_width(1)
                if self.page == start_page:
                    self.line(22, start_y, 22, end_y)
                else:
                    # Content crossed a page break — draw bar on the new page only
                    self.line(22, self.t_margin, 22, end_y)
                self.set_line_width(0.3)
        self.ln(self._s(3))

    def blockquote_height(self, text):
        self.set_font('DejaVu', 'I', self._s(10))
        line_h = self._s(6)
        spacer = self._s(4)
        total = 0
        for bq_line in text.split('\n'):
            if not bq_line.strip():
                total += spacer
                continue
            formatted = self.handle_inline_formatting(bq_line)
            lines = self._wrap_lines(formatted, 155)
            total += len(lines) * line_h
        return total + self._s(3)

    def write_bullet(self, text, indent=0):
        self.set_font('DejaVu', '', self._s(10))
        self.set_text_color(34, 34, 34)
        x = 25 + indent * 8
        self.set_x(x)
        bullet_char = chr(0x2022)
        self.cell(self._s(4), self._s(6), bullet_char, new_x="END")
        self.cell(self._s(2), self._s(6), '', new_x="END")
        text = self.handle_inline_formatting(text)
        self.multi_cell(170 - indent * 8 - self._s(6), self._s(6), text)
        self.ln(self._s(1))

    def write_table(self, headers, rows):
        block_h = self.table_height(headers, rows)
        self._ensure_keep_together(block_h)
        self.set_font('DejaVu', 'B', self._s(9))
        col_count = len(headers)
        col_w = 170 / col_count
        self.set_fill_color(22, 33, 62)
        self.set_text_color(255, 255, 255)
        for h in headers:
            self.cell(col_w, self._s(8), self.handle_inline_formatting(h.strip()), border=1, fill=True, align='C')
        self.ln()
        self.set_font('DejaVu', '', self._s(9))
        for i, row in enumerate(rows):
            if i % 2 == 0:
                self.set_fill_color(248, 249, 250)
            else:
                self.set_fill_color(255, 255, 255)
            self.set_text_color(34, 34, 34)
            for cell in row:
                self.cell(col_w, self._s(7), self.handle_inline_formatting(cell.strip()), border=1, fill=True)
            self.ln()
        self.ln(self._s(3))

    def table_height(self, headers, rows):
        header_h = self._s(8)
        row_h = self._s(7)
        return header_h + (len(rows) * row_h) + self._s(3)

    def write_hr(self):
        self.set_draw_color(200, 200, 200)
        self.set_line_width(0.3)
        self.line(20, self.get_y(), 190, self.get_y())
        self.ln(self._s(5))

    def write_image(self, path, width=None):
        if not os.path.exists(path):
            return

        img_path = path
        tmp_path = None

        if path.lower().endswith('.svg'):
            tmp_path = rasterize_svg(path)
            if not tmp_path:
                print(f"WARNING: Could not rasterize SVG: {path}")
                return
            img_path = tmp_path

        render_width, render_height = self._compute_image_render_size(img_path, width)
        if render_height > 0:
            self._ensure_keep_together(render_height + self._s(5))
        x = (210 - render_width) / 2
        self.image(img_path, x=x, w=render_width)
        self.ln(5)

        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

    def _compute_image_render_size(self, img_path, width=None):
        max_w = self.max_image_width
        if width is not None:
            render_width = min(max_w, width)
            try:
                with PILImage.open(img_path) as im:
                    img_w_px, img_h_px = im.size
                render_height = (img_h_px / img_w_px) * render_width if img_w_px else 0
            except Exception:
                render_height = 0
            return render_width, render_height

        try:
            with PILImage.open(img_path) as im:
                img_w_px, img_h_px = im.size
                dpi = im.info.get('dpi', None)
                if dpi and dpi[0] > 100:
                    effective_dpi = dpi[0]
                else:
                    effective_dpi = self.image_dpi_fallback
                img_w_mm = img_w_px / effective_dpi * 25.4
                img_h_mm = img_h_px / effective_dpi * 25.4
            render_width = min(max_w, img_w_mm)
            scale = render_width / img_w_mm if img_w_mm else 1
            render_height = img_h_mm * scale
        except Exception:
            render_width = max_w
            render_height = 0
        return render_width, render_height


def is_heading(line):
    return re.match(r'^\s*#{1,6}\s+.+', line) is not None


def rasterize_svg(svg_path):
    try:
        import cairosvg  # type: ignore
    except Exception:
        return None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as tmp:
            cairosvg.svg2png(url=svg_path, write_to=tmp.name)
            return tmp.name
    except Exception:
        return None


def render_mermaid_diagram(code):
    mmdc = shutil.which('mmdc')
    npx = shutil.which('npx')
    if not mmdc and not npx:
        return None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mmd') as src:
            src.write(code.encode('utf-8'))
            src_path = src.name

        with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as out:
            out_path = out.name

        if mmdc:
            cmd = [mmdc, '-i', src_path, '-o', out_path]
        else:
            cmd = [npx, '-y', '@mermaid-js/mermaid-cli', '-i', src_path, '-o', out_path]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        if result.returncode != 0 or not os.path.exists(out_path):
            try:
                os.remove(out_path)
            except OSError:
                pass
            return None

        return out_path
    except Exception:
        return None
    finally:
        try:
            if 'src_path' in locals() and os.path.exists(src_path):
                os.remove(src_path)
        except OSError:
            pass


def load_config():
    raw = os.environ.get('MD_TO_PDF_CONFIG')
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def parse_md_to_pdf(md_path, pdf_path):
    with open(md_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    base_dir = os.path.dirname(os.path.abspath(md_path))
    config = load_config()
    pdf = MarkdownPDF(config)
    pdf.alias_nb_pages()
    enable_page_breaks = bool(config.get('pageBreaks', True))
    keep_blocks_together = bool(config.get('keepBlocksTogether', True))

    i = 0
    while i < len(lines):
        line = lines[i].rstrip()

        if not line.strip():
            i += 1
            continue

        if line.strip() in ('---', '***', '___'):
            pdf.write_hr()
            i += 1
            continue

        if line.strip().startswith('```'):
            fence = line.strip()[3:].strip().lower()
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i].rstrip())
                i += 1
            i += 1
            code_text = '\n'.join(code_lines)

            if fence == 'mermaid':
                img_path = render_mermaid_diagram(code_text)
                if img_path:
                    pdf.write_image(img_path, width=120)
                    try:
                        os.remove(img_path)
                    except OSError:
                        pass
                else:
                    pdf.write_code_block(code_text)
            else:
                pdf.write_code_block(code_text)
            continue

        heading_match = re.match(r'^(#{1,6})\s+(.+)', line)
        if heading_match:
            level = len(heading_match.group(1))
            text = heading_match.group(2).strip()
            if level == 1:
                pdf.write_title(text)
            elif level == 2:
                pdf.write_h2(text)
            elif level == 3:
                pdf.write_h3(text)
            else:
                pdf.write_h4(text)
            i += 1
            continue

        if line.startswith('>'):
            bq_lines = []
            while i < len(lines) and lines[i].strip().startswith('>'):
                bq_lines.append(lines[i].strip().lstrip('>').strip())
                i += 1
            pdf.write_blockquote('\n'.join(bq_lines))
            continue

        img_match = re.match(r'!\[.*?\]\((.+?)\)', line.strip())
        if img_match:
            img_path = os.path.join(base_dir, img_match.group(1))
            pdf.write_image(img_path)
            i += 1
            continue

        img_tag = re.search(r'<img\s+src="([^"]+)"', line)
        if img_tag:
            img_path = os.path.join(base_dir, img_tag.group(1))
            width_match = re.search(r'width="(\d+)(%)?"', line)
            w = None
            if width_match:
                raw = int(width_match.group(1))
                if width_match.group(2) == '%':
                    w = pdf.max_image_width * (raw / 100.0)
                else:
                    w = raw
            pdf.write_image(img_path, width=w)
            i += 1
            continue

        if '|' in line and i + 1 < len(lines) and re.match(r'\s*\|[\s\-:|]+\|', lines[i + 1]):
            headers = [c.strip() for c in line.strip().strip('|').split('|')]
            i += 2
            rows = []
            while i < len(lines) and '|' in lines[i] and lines[i].strip():
                cells = [c.strip() for c in lines[i].strip().strip('|').split('|')]
                rows.append(cells)
                i += 1
            pdf.write_table(headers, rows)
            continue

        bullet_match = re.match(r'^(\s*)-\s+(.+)', line)
        if bullet_match:
            indent = len(bullet_match.group(1)) // 2
            pdf.write_bullet(bullet_match.group(2), indent)
            i += 1
            continue

        if line.strip().startswith('<div') or line.strip().startswith('</div'):
            if enable_page_breaks and ('page-break' in line or 'break-before' in line or 'break-after' in line):
                pdf.add_page()
            i += 1
            continue

        if line.strip().lower() in ('\\newpage', '\\pagebreak'):
            if enable_page_breaks:
                pdf.add_page()
            i += 1
            continue

        para_lines = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not is_heading(lines[i]) and \
            not lines[i].startswith('```') and not lines[i].startswith('>') and \
            not lines[i].strip().startswith('-') and not lines[i].strip() in ('---', '***') and \
            '|' not in lines[i]:
            para_lines.append(lines[i].rstrip())
            i += 1

        # Look-ahead: if next non-empty content is a code block, keep paragraph + code together
        if keep_blocks_together:
            j = i
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and lines[j].strip().startswith('```'):
                # Peek at the code block to calculate its height
                code_lines = []
                k = j + 1
                while k < len(lines) and not lines[k].strip().startswith('```'):
                    code_lines.append(lines[k].rstrip())
                    k += 1
                code_h = pdf.code_block_height('\n'.join(code_lines))
                para_h = pdf.paragraph_height('\n'.join(para_lines))
                combined = para_h + code_h
                pdf._ensure_keep_together(combined)

        pdf.write_paragraph('\n'.join(para_lines))

    pdf.output(pdf_path)
    print(f'PDF saved: {pdf_path}')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python md_to_pdf.py <input.md> [output.pdf]")
        sys.exit(1)
    md_file = sys.argv[1]
    pdf_file = os.path.splitext(md_file)[0] + '.pdf'
    if len(sys.argv) > 2:
        pdf_file = sys.argv[2]
    parse_md_to_pdf(md_file, pdf_file)
    print("Done!")
