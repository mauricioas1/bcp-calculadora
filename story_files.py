"""Extrai o texto de uma história enviada como arquivo (DOCX, TXT ou PDF).

Tudo acontece em memória: o arquivo não é gravado, e nem o nome nem o conteúdo vão para o log.
O texto extraído só preenche o campo da história; o usuário revisa antes de calcular.
"""

import io
import re
import zipfile
from xml.etree import ElementTree

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_DOCX_XML_BYTES = 30 * 1024 * 1024  # proteção contra zip bomb no document.xml
MAX_PDF_PAGES = 300
EXTENSIONS = ("docx", "txt", "pdf")

WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class StoryFileError(ValueError):
    """Erro com mensagem pronta para o usuário."""


def extension_of(filename):
    match = re.search(r"\.([A-Za-z0-9]+)$", filename or "")
    return match.group(1).lower() if match else ""


def extract(filename, data):
    """Retorna o texto do arquivo, normalizado, ou levanta StoryFileError."""
    ext = extension_of(filename)
    if ext == "doc":
        raise StoryFileError("Arquivos .doc antigos não são aceitos. Salve como .docx e envie de novo.")
    if ext not in EXTENSIONS:
        raise StoryFileError("Formato não aceito. Envie um arquivo DOCX, TXT ou PDF.")
    if not data:
        raise StoryFileError("O arquivo está vazio.")
    if len(data) > MAX_FILE_BYTES:
        raise StoryFileError(f"O arquivo passa de {MAX_FILE_BYTES // (1024 * 1024)} MB.")

    text = {"docx": _docx, "txt": _txt, "pdf": _pdf}[ext](data)
    text = normalize(text)
    if not text:
        if ext == "pdf":
            raise StoryFileError("Não há texto selecionável neste PDF (pode ser uma imagem escaneada). Copie o texto e cole no campo.")
        raise StoryFileError("Não foi encontrado texto no arquivo.")
    return text


def normalize(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _txt(data):
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _docx(data):
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        info = archive.getinfo("word/document.xml")
    except (zipfile.BadZipFile, KeyError):
        raise StoryFileError("O arquivo não parece ser um DOCX válido.") from None
    if info.file_size > MAX_DOCX_XML_BYTES:
        raise StoryFileError("O conteúdo do DOCX é grande demais para ser lido.")
    try:
        xml = archive.read(info)
    except (zipfile.BadZipFile, OSError, RuntimeError):
        raise StoryFileError("O arquivo não parece ser um DOCX válido.") from None
    if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
        raise StoryFileError("O arquivo não parece ser um DOCX válido.")
    try:
        root = ElementTree.fromstring(xml)
    except ElementTree.ParseError:
        raise StoryFileError("O arquivo não parece ser um DOCX válido.") from None

    paragraphs = []
    for paragraph in root.iter(f"{WORD_NS}p"):
        parts = []
        for node in paragraph.iter():
            if node.tag == f"{WORD_NS}t":
                parts.append(node.text or "")
            elif node.tag == f"{WORD_NS}tab":
                parts.append("\t")
            elif node.tag in (f"{WORD_NS}br", f"{WORD_NS}cr"):
                parts.append("\n")
        prefix = "- " if paragraph.find(f"{WORD_NS}pPr/{WORD_NS}numPr") is not None else ""
        paragraphs.append(prefix + "".join(parts))
    return "\n".join(paragraphs)


def _pdf(data):
    try:
        from pypdf import PdfReader
    except ImportError:
        raise StoryFileError("A leitura de PDF não está disponível neste servidor. Use DOCX ou TXT.") from None
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise StoryFileError("O PDF está protegido por senha.")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise StoryFileError(f"O PDF tem mais de {MAX_PDF_PAGES} páginas.")
        return "\n\n".join((page.extract_text() or "") for page in reader.pages)
    except StoryFileError:
        raise
    except Exception:  # pypdf levanta tipos variados para arquivos corrompidos
        raise StoryFileError("O arquivo não parece ser um PDF válido.") from None
