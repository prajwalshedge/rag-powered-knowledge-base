"""
rag/parser.py

Extracts raw text from PDF, DOCX, and TXT files.
Returns structured output with per-page/section metadata
so downstream chunking can preserve source references.
"""

from pathlib import Path
from dataclasses import dataclass
import PyPDF2
import docx


@dataclass
class ParsedPage:
    """Represents one logical unit of extracted text (page, section, etc.)."""
    page_number: int       # 1-based
    text: str
    char_count: int


@dataclass
class ParsedDocument:
    """Full parsed result for a document."""
    file_path: str
    file_type: str
    pages: list[ParsedPage]

    @property
    def full_text(self) -> str:
        return "\n\n".join(p.text for p in self.pages if p.text.strip())

    @property
    def total_chars(self) -> int:
        return sum(p.char_count for p in self.pages)


def parse_file(file_path: str) -> ParsedDocument:
    """
    Entry point. Dispatches to the correct parser based on file extension.
    Returns a ParsedDocument with per-page text and metadata.
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    parsers = {
        ".pdf": _parse_pdf,
        ".docx": _parse_docx,
        ".txt": _parse_txt,
    }

    if suffix not in parsers:
        raise ValueError(f"Unsupported file type: {suffix}. Supported: {list(parsers.keys())}")

    return parsers[suffix](file_path)


def _parse_pdf(file_path: str) -> ParsedDocument:
    """
    Extract text page-by-page from a PDF.
    Preserves page numbers for source citation.
    """
    pages = []
    with open(file_path, "rb") as f:
        reader = PyPDF2.PdfReader(f)
        for page_num, page in enumerate(reader.pages, start=1):
            raw = page.extract_text() or ""
            # Normalize whitespace: collapse multiple spaces/newlines
            cleaned = " ".join(raw.split())
            if cleaned:
                pages.append(ParsedPage(
                    page_number=page_num,
                    text=cleaned,
                    char_count=len(cleaned),
                ))

    return ParsedDocument(file_path=file_path, file_type="pdf", pages=pages)


def _parse_docx(file_path: str) -> ParsedDocument:
    """
    Extract text from DOCX paragraph by paragraph.
    Groups paragraphs into logical 'pages' of ~3000 chars each
    to keep consistent with PDF page-level granularity.
    """
    doc = docx.Document(file_path)
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]

    # Group paragraphs into pseudo-pages (~3000 chars per page)
    pages = []
    current_parts: list[str] = []
    current_len = 0
    page_num = 1
    PAGE_CHAR_LIMIT = 3000

    for para in paragraphs:
        current_parts.append(para)
        current_len += len(para)
        if current_len >= PAGE_CHAR_LIMIT:
            text = "\n".join(current_parts)
            pages.append(ParsedPage(page_number=page_num, text=text, char_count=len(text)))
            page_num += 1
            current_parts = []
            current_len = 0

    # Flush remaining paragraphs
    if current_parts:
        text = "\n".join(current_parts)
        pages.append(ParsedPage(page_number=page_num, text=text, char_count=len(text)))

    return ParsedDocument(file_path=file_path, file_type="docx", pages=pages)


def _parse_txt(file_path: str) -> ParsedDocument:
    """
    Read plain text file. Splits into pseudo-pages by line count (~50 lines each).
    """
    raw = Path(file_path).read_text(encoding="utf-8")
    lines = raw.splitlines()
    LINES_PER_PAGE = 50

    pages = []
    for i in range(0, max(len(lines), 1), LINES_PER_PAGE):
        chunk_lines = lines[i: i + LINES_PER_PAGE]
        text = "\n".join(chunk_lines).strip()
        if text:
            page_num = (i // LINES_PER_PAGE) + 1
            pages.append(ParsedPage(page_number=page_num, text=text, char_count=len(text)))

    # Handle empty file
    if not pages:
        pages.append(ParsedPage(page_number=1, text="", char_count=0))

    return ParsedDocument(file_path=file_path, file_type="txt", pages=pages)
