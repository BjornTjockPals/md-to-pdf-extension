import base64
import os
import shutil
import tempfile
import unittest

import md_to_pdf


class TestMarkdownToPdf(unittest.TestCase):
    def _write_and_convert(self, md_text, extra_files=None):
        with tempfile.TemporaryDirectory() as tmp_dir:
            md_path = os.path.join(tmp_dir, "input.md")
            pdf_path = os.path.join(tmp_dir, "output.pdf")

            if extra_files:
                for name, content in extra_files.items():
                    file_path = os.path.join(tmp_dir, name)
                    with open(file_path, "wb") as f:
                        f.write(content)

            with open(md_path, "w", encoding="utf-8") as f:
                f.write(md_text)

            md_to_pdf.parse_md_to_pdf(md_path, pdf_path)
            self.assertTrue(os.path.exists(pdf_path))
            self.assertGreater(os.path.getsize(pdf_path), 0)

    def test_headings_and_long_lines(self):
        md_text = (
            "# Title Heading With A Very Long Line That Should Wrap Instead Of Getting Cut Off\n"
            "## Subtitle That Is Also Quite Long And Should Wrap Properly\n"
            "### Section Heading\n"
            "#### Minor Heading Level 4\n"
            "##### Minor Heading Level 5\n"
            "###### Minor Heading Level 6\n\n"
            "Regular paragraph to make sure nothing breaks.\n"
        )
        self._write_and_convert(md_text)

    def test_paragraphs_lists_and_quotes(self):
        md_text = (
            "This is a paragraph with **bold** and *italic* and `code`.\n"
            "Still same paragraph line.\n\n"
            "> Quoted line one\n"
            "> Quoted line two\n\n"
            "- Bullet one\n"
            "  - Nested bullet\n"
            "- Bullet three\n"
        )
        self._write_and_convert(md_text)

    def test_code_block_table_and_hr(self):
        md_text = (
            "---\n\n"
            "```\n"
            "code block line 1\n"
            "code block line 2\n"
            "```\n\n"
            "| Col1 | Col2 |\n"
            "| ---- | ---- |\n"
            "| A    | B    |\n"
            "| C    | D    |\n"
        )
        self._write_and_convert(md_text)

    def test_image_markdown_and_html_tag(self):
        png_data = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR4nGNgYAAAAAMA"
            "ASsJTYQAAAAASUVORK5CYII="
        )
        md_text = (
            "![tiny](tiny.png)\n"
            "<img src=\"tiny.png\" width=\"40\" />\n"
        )
        self._write_and_convert(md_text, extra_files={"tiny.png": png_data})

    def test_missing_image_is_ignored(self):
        md_text = "![missing](nope.png)\n"
        self._write_and_convert(md_text)

    def test_svg_image_if_available(self):
        try:
            import cairosvg  # noqa: F401
        except Exception:
            self.skipTest("cairosvg not installed")

        svg_text = (
            "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"100\" height=\"50\">"
            "<rect x=\"0\" y=\"0\" width=\"100\" height=\"50\" fill=\"#336699\"/>"
            "</svg>"
        )
        md_text = "![vector](vector.svg)\n"
        self._write_and_convert(md_text, extra_files={"vector.svg": svg_text.encode("utf-8")})

    def test_mermaid_if_available(self):
        if not shutil.which("mmdc") and not shutil.which("npx"):
            self.skipTest("Mermaid CLI not available")

        md_text = (
            "```mermaid\n"
            "graph TD;\n"
            "A[Start] --> B{Is it?};\n"
            "B -->|Yes| C[OK];\n"
            "B -->|No| D[End];\n"
            "```\n"
        )
        self._write_and_convert(md_text)


if __name__ == "__main__":
    unittest.main()
