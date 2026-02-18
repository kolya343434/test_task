from __future__ import annotations

import shutil
import subprocess
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import py7zr
from docx import Document
from openpyxl import Workbook

def main() -> None:
    base_dir = Path(__file__).resolve().parent
    storage_dir = base_dir / "storage"

    texts_dir = storage_dir / "texts"
    docs_dir = storage_dir / "docs"
    sheets_dir = storage_dir / "sheets"
    pdfs_dir = storage_dir / "pdfs"
    archives_dir = storage_dir / "archives"
    corrupted_dir = storage_dir / "corrupted"

    for d in [
        texts_dir,
        docs_dir,
        sheets_dir,
        pdfs_dir,
        archives_dir,
        corrupted_dir,
    ]:
        d.mkdir(parents=True, exist_ok=True)

    # 1) TXT
    notes_txt = texts_dir / "notes.txt"
    notes_txt.write_text(
        "\n".join(
            [
                "Заметки по проекту.",
                "Ключевые слова: бюджет, отчёт, университет, Москва, Python.",
                "Консультант: Иван Петров.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    # 2) DOCX (+ DOC как переименованный DOCX)
    report_docx = docs_dir / "report.docx"
    _write_docx(
        report_docx,
        [
            "Отчёт по продажам за 2026 год.",
            "Город: Москва.",
            "Ключевые слова для поиска: budget, revenue, consultant.",
        ],
    )
    legacy_doc = docs_dir / "legacy_report.doc"
    shutil.copyfile(report_docx, legacy_doc)

    # 3) XLSX (+ XLS как переименованный XLSX)
    budget_xlsx = sheets_dir / "budget.xlsx"
    _write_xlsx(
        budget_xlsx,
        [
            ["month", "revenue", "costs", "city"],
            ["2026-01", 120000, 70000, "Москва"],
            ["2026-02", 135000, 72000, "Москва"],
            ["2026-03", 128000, 69000, "Санкт-Петербург"],
        ],
    )
    legacy_xls = sheets_dir / "budget_legacy.xls"
    shutil.copyfile(budget_xlsx, legacy_xls)

    # 4) PDF
    manual_pdf = pdfs_dir / "manual.pdf"
    _write_simple_pdf(
        manual_pdf,
        [
            "Инструкция пользователя.",
            "Этот PDF используется для тестирования полнотекстового поиска.",
            "Ключевые слова: python, sqlite, fts5, документ.",
        ],
    )

    # 5) Corrupted files (для проверки обработки ошибок)
    (corrupted_dir / "broken.pdf").write_bytes(b"%PDF-1.4\nthis is not a valid pdf")
    (corrupted_dir / "broken.zip").write_bytes(b"not a zip")

    # 6) ZIP с вложенными документами + вложенный архив
    zip_path = archives_dir / "bundle.zip"
    with TemporaryDirectory(prefix="zip_nested_") as tmp:
        tmp_dir = Path(tmp)
        nested_zip = tmp_dir / "inner_archive.zip"
        with zipfile.ZipFile(nested_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("inner_text.txt", "Вложенный архив. Ключ: университет.\n")

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(notes_txt, arcname="docs/notes.txt")
            zf.write(report_docx, arcname="docs/report.docx")
            zf.write(budget_xlsx, arcname="sheets/budget.xlsx")
            zf.write(manual_pdf, arcname="pdf/manual.pdf")
            zf.write(nested_zip, arcname="archives/inner_archive.zip")

    # 7) 7Z с вложенными документами
    seven_path = archives_dir / "bundle.7z"
    with py7zr.SevenZipFile(seven_path, "w") as z:
        z.write(notes_txt, arcname="texts/notes.txt")
        z.write(legacy_doc, arcname="docs/legacy_report.doc")
        z.write(legacy_xls, arcname="sheets/budget_legacy.xls")
        z.write(manual_pdf, arcname="pdf/manual.pdf")

    # 8) RAR (опционально: требует rar.exe / WinRAR CLI)
    rar_path = archives_dir / "bundle.rar"
    created = _try_create_rar(rar_path, [notes_txt, report_docx, budget_xlsx, manual_pdf])
    if not created:
        # Если rar недоступен — создаём ZIP-архив с расширением .rar:
        # 1) файл реально содержит вложенные документы
        # 2) краулер может извлечь вложения через fallback (см. crawler.py)
        with zipfile.ZipFile(rar_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(notes_txt, arcname="docs/notes.txt")
            zf.write(report_docx, arcname="docs/report.docx")
            zf.write(budget_xlsx, arcname="sheets/budget.xlsx")
            zf.write(manual_pdf, arcname="pdf/manual.pdf")

    print("Test storage generated in:", storage_dir)
    print("- Documents:", report_docx.name, legacy_doc.name, budget_xlsx.name, legacy_xls.name)
    print("- Text:", notes_txt.name)
    print("- PDF:", manual_pdf.name)
    print("- Archives:", zip_path.name, seven_path.name, rar_path.name)


def _write_docx(path: Path, paragraphs: list[str]) -> None:
    """Create a simple .docx with paragraphs."""
    doc = Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    doc.save(path)


def _write_xlsx(path: Path, rows: list[list[object]]) -> None:
    """Create a simple .xlsx spreadsheet."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    for row in rows:
        ws.append(row)
    wb.save(path)


def _escape_pdf_text(text: str) -> str:
    # PDF string uses () and backslash as special characters.
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _write_simple_pdf(path: Path, lines: list[str]) -> None:
    """Write a minimal PDF with selectable text (enough for PyPDF2 to extract)."""
    content_lines: list[str] = ["BT", "/F1 12 Tf", "72 720 Td"]
    first = True
    for line in lines:
        if not first:
            content_lines.append("0 -16 Td")
        first = False
        content_lines.append(f"({_escape_pdf_text(line)}) Tj")
    content_lines.append("ET")
    content = "\n".join(content_lines).encode("utf-8")

    objects: list[bytes] = []
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    objects.append(
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
    )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    objects.append(
        b"<< /Length "
        + str(len(content)).encode("ascii")
        + b" >>\nstream\n"
        + content
        + b"\nendstream"
    )

    pdf = bytearray()
    pdf.extend(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")

    offsets: list[int] = [0]
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{i} 0 obj\n".encode("ascii"))
        pdf.extend(obj)
        pdf.extend(b"\nendobj\n")

    xref_start = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    pdf.extend(b"trailer\n")
    pdf.extend(f"<< /Size {len(objects) + 1} /Root 1 0 R >>\n".encode("ascii"))
    pdf.extend(b"startxref\n")
    pdf.extend(f"{xref_start}\n".encode("ascii"))
    pdf.extend(b"%%EOF\n")

    path.write_bytes(pdf)


def _try_create_rar(rar_path: Path, files: list[Path]) -> bool:
    """Try to create a .rar using external rar.exe/rar CLI. Returns True on success."""
    rar_exe = shutil.which("rar") or shutil.which("rar.exe")
    if not rar_exe:
        return False

    # WinRAR CLI usage: rar a archive.rar file1 file2 ...
    cmd = [rar_exe, "a", "-ep1", str(rar_path), *[str(p) for p in files]]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        return True
    except Exception:
        return False


if __name__ == "__main__":
    main()
