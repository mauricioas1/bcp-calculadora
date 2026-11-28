import io
import os
import sys
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_module  # noqa: E402
import story_files  # noqa: E402
from story_files import StoryFileError, extract  # noqa: E402

try:
    import pypdf  # noqa: F401
    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def make_docx(body_xml):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", f'<?xml version="1.0" encoding="UTF-8"?><w:document {W}><w:body>{body_xml}</w:body></w:document>')
    return buffer.getvalue()


def paragraph(text, bullet=False):
    props = '<w:pPr><w:numPr><w:numId w:val="1"/></w:numPr></w:pPr>' if bullet else ""
    return f"<w:p>{props}<w:r><w:t>{text}</w:t></w:r></w:p>"


def make_pdf(lines):
    """PDF mínimo com texto selecionável (fonte Helvetica, WinAnsi)."""
    content = "BT /F1 12 Tf 72 720 Td " + " ".join(f"({line}) Tj 0 -16 Td" for line in lines) + " ET"
    stream = content.encode("cp1252")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


class ExtractTest(unittest.TestCase):
    def test_txt_utf8_and_cp1252(self):
        self.assertEqual(extract("h.txt", "Como cliente, quero pagar via PIX.".encode("utf-8")), "Como cliente, quero pagar via PIX.")
        self.assertEqual(extract("h.TXT", "Validação de cupom".encode("cp1252")), "Validação de cupom")
        self.assertEqual(extract("h.txt", "﻿Com BOM".encode("utf-8")), "Com BOM")
        self.assertEqual(extract("h.txt", "UTF-16 ação".encode("utf-16")), "UTF-16 ação")

    def test_txt_normalizes_blank_lines(self):
        self.assertEqual(extract("h.txt", b"linha 1\r\n\r\n\r\n\r\nlinha 2   \n"), "linha 1\n\nlinha 2")

    def test_docx_paragraphs_and_bullets(self):
        data = make_docx(paragraph("Como gestor, quero aprovar crédito.") + paragraph("Validar o limite", bullet=True)
                         + '<w:p><w:r><w:t>A</w:t><w:tab/><w:t>B</w:t><w:br/><w:t>C</w:t></w:r></w:p>')
        self.assertEqual(extract("historia.docx", data), "Como gestor, quero aprovar crédito.\n- Validar o limite\nA\tB\nC")

    def test_invalid_docx(self):
        with self.assertRaises(StoryFileError):
            extract("h.docx", b"isto nao e um zip")
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("word/document.xml", f'<!DOCTYPE x [<!ENTITY a "b">]><w:document {W}/>')
        with self.assertRaises(StoryFileError):
            extract("h.docx", buffer.getvalue())

    @unittest.skipUnless(HAS_PYPDF, "pypdf não instalado")
    def test_pdf_text(self):
        text = extract("h.pdf", make_pdf(["Como cliente, quero pagar via PIX.", "Validar cupom."]))
        self.assertIn("Como cliente, quero pagar via PIX.", text)
        self.assertIn("Validar cupom.", text)

    @unittest.skipUnless(HAS_PYPDF, "pypdf não instalado")
    def test_pdf_without_text_and_invalid(self):
        with self.assertRaisesRegex(StoryFileError, "texto selecionável"):
            extract("h.pdf", make_pdf([]))
        with self.assertRaisesRegex(StoryFileError, "PDF válido"):
            extract("h.pdf", b"%PDF-1.4 quebrado")

    def test_rejected_formats_and_sizes(self):
        with self.assertRaisesRegex(StoryFileError, r"\.docx"):
            extract("h.doc", b"x")
        with self.assertRaisesRegex(StoryFileError, "Formato"):
            extract("h.rtf", b"x")
        with self.assertRaisesRegex(StoryFileError, "vazio"):
            extract("h.txt", b"")
        with self.assertRaisesRegex(StoryFileError, "MB"):
            extract("h.txt", b"a" * (story_files.MAX_FILE_BYTES + 1))
        with self.assertRaisesRegex(StoryFileError, "texto"):
            extract("h.txt", b"  \n \n")


class StoryFileApiTest(unittest.TestCase):
    def setUp(self):
        self.client = app_module.app.test_client()

    def upload(self, name, data):
        return self.client.post("/api/historia/arquivo", data={"file": (io.BytesIO(data), name)}, content_type="multipart/form-data")

    def test_returns_text(self):
        response = self.upload("historia.docx", make_docx(paragraph("Como cliente, quero um checkout com PIX.")))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"text": "Como cliente, quero um checkout com PIX.", "truncated": False, "chars": 40})

    def test_truncates_to_story_limit(self):
        body = self.upload("h.txt", b"a" * (app_module.MAX_STORY_CHARS + 50)).get_json()
        self.assertTrue(body["truncated"])
        self.assertEqual(len(body["text"]), app_module.MAX_STORY_CHARS)
        self.assertEqual(body["chars"], app_module.MAX_STORY_CHARS + 50)

    def test_errors(self):
        self.assertEqual(self.client.post("/api/historia/arquivo").status_code, 400)
        response = self.upload("h.png", b"\x89PNG")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["code"], "invalid_story_file")

    def test_page_has_import_controls(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('id="story-file-input"', html)
        self.assertIn('accept=".docx,.txt,.pdf', html)


if __name__ == "__main__":
    unittest.main()
