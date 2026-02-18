from __future__ import annotations

import logging
import zipfile
from io import BytesIO
from pathlib import Path

from docx import Document
from openpyxl import load_workbook
from PyPDF2 import PdfReader

logger = logging.getLogger(__name__)


TEXT_ENCODINGS_TO_TRY: tuple[str, ...] = (
    "utf-8",
    "utf-8-sig",
    "cp1251",
    "latin1",
)


def detect_file_type(path: Path) -> str:
    """Best-effort file type detection based on suffix + simple magic checks."""
    suffix = path.suffix.lower().lstrip(".")
    if suffix in {"doc", "docx"}:
        return "docx" if _looks_like_docx(path) else "doc"
    if suffix in {"xls", "xlsx"}:
        return "xlsx" if _looks_like_xlsx(path) else "xls"
    if suffix in {"pdf", "txt", "zip", "rar", "7z"}:
        return suffix
    return suffix or "unknown"


def extract_text(path: Path) -> str:
    """Extract text from a document. Returns empty string on errors."""
    file_type = detect_file_type(path)
    try:
        if file_type in {"txt"}:
            return _extract_txt(path)
        if file_type in {"docx"}:
            return _extract_docx(path)
        if file_type in {"xlsx"}:
            return _extract_xlsx(path)
        if file_type in {"pdf"}:
            return _extract_pdf(path)

        # For legacy extensions we don't have dedicated parsers here.
        # In test storage we use "renamed" OOXML files, so we still try OOXML first.
        if file_type in {"doc"} and _looks_like_docx(path):
            return _extract_docx(path)
        if file_type in {"xls"} and _looks_like_xlsx(path):
            return _extract_xlsx(path)

        # Fallback: try reading as text (works for plain-text disguised files).
        return _extract_txt(path)
    except Exception as exc:
        logger.warning("Failed to extract text from %s (%s): %s", path, file_type, exc)
        return ""


def _extract_txt(path: Path) -> str:
    data = path.read_bytes()
    for enc in TEXT_ENCODINGS_TO_TRY:
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _extract_docx(path: Path) -> str:
    doc = Document(str(path))
    chunks: list[str] = []

    for p in doc.paragraphs:
        if p.text:
            chunks.append(p.text)

    # Also include tables (often used in office docs).
    for table in doc.tables:
        for row in table.rows:
            row_text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_text:
                chunks.append("\t".join(row_text))

    return "\n".join(chunks).strip()


def _extract_xlsx(path: Path) -> str:
    # Pass BytesIO to avoid relying on file extension (helps with renamed .xls -> .xlsx test files)
    # and to prevent Windows file locking issues during temp directory cleanup.
    wb = load_workbook(filename=BytesIO(path.read_bytes()), read_only=True, data_only=True)
    try:
        chunks: list[str] = []
        for name in wb.sheetnames:
            ws = wb[name]
            chunks.append(f"[sheet] {name}")
            for row in ws.iter_rows(values_only=True):
                values = ["" if v is None else str(v) for v in row]
                if any(values):
                    chunks.append("\t".join(values))
        return "\n".join(chunks).strip()
    finally:
        try:
            wb.close()
        except Exception:
            pass


def _extract_pdf(path: Path) -> str:
    # Keep file handle lifecycle explicit (prevents locked temp files on Windows).
    with path.open("rb") as f:
        reader = PdfReader(f)
        chunks: list[str] = []
        for page in reader.pages:
            text = page.extract_text() or ""
            if text.strip():
                chunks.append(text)
        return "\n".join(chunks).strip()


def _looks_like_docx(path: Path) -> bool:
    return _zip_contains(path, "word/document.xml")


def _looks_like_xlsx(path: Path) -> bool:
    return _zip_contains(path, "xl/workbook.xml")


def _zip_contains(path: Path, member: str) -> bool:
    try:
        if not zipfile.is_zipfile(path):
            return False
        with zipfile.ZipFile(path) as zf:
            return member in set(zf.namelist())
    except Exception:
        return False
