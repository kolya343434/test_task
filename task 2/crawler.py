from __future__ import annotations

import logging
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import py7zr
import rarfile

from extractor import detect_file_type, extract_text

logger = logging.getLogger(__name__)

DOC_EXTS = {".doc", ".docx", ".xls", ".xlsx", ".pdf", ".txt"}
ARCHIVE_EXTS = {".zip", ".rar", ".7z"}
SUPPORTED_EXTS = DOC_EXTS | ARCHIVE_EXTS


def crawl_storage(storage_dir: Path) -> list[dict[str, object]]:
    """Recursively scan storage_dir and return a list of extracted records."""
    records: list[dict[str, object]] = []
    seen: set[str] = set()

    if not storage_dir.exists():
        logger.warning("Storage directory does not exist: %s", storage_dir)
        return records

    for path in storage_dir.rglob("*"):
        if path.is_file():
            _process_file(path, virtual_path=None, records=records, seen=seen)

    return records


def _process_file(
    path: Path,
    *,
    virtual_path: str | None,
    records: list[dict[str, object]],
    seen: set[str],
) -> None:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTS:
        return

    logical_path = virtual_path or str(path.resolve())
    if logical_path in seen:
        return
    seen.add(logical_path)

    file_type = detect_file_type(path)
    try:
        file_size = int(path.stat().st_size)
    except Exception:
        file_size = 0

    if suffix in ARCHIVE_EXTS:
        # Store archive metadata too (content is extracted from nested documents).
        records.append(
            {
                "filename": path.name,
                "full_path": logical_path,
                "file_type": file_type,
                "file_size": file_size,
                "extracted_text": "",
            }
        )
        _process_archive(path, archive_virtual_path=logical_path, records=records, seen=seen)
        return

    text = extract_text(path)
    records.append(
        {
            "filename": path.name,
            "full_path": logical_path,
            "file_type": file_type,
            "file_size": file_size,
            "extracted_text": text,
        }
    )


def _process_archive(
    archive_path: Path,
    *,
    archive_virtual_path: str,
    records: list[dict[str, object]],
    seen: set[str],
) -> None:
    """Extract archive to a temp dir and process nested documents recursively."""
    suffix = archive_path.suffix.lower()
    with TemporaryDirectory(prefix="crawler_extract_") as tmp:
        tmp_dir = Path(tmp)
        try:
            if suffix == ".zip":
                with zipfile.ZipFile(archive_path) as zf:
                    zf.extractall(tmp_dir)
            elif suffix == ".7z":
                with py7zr.SevenZipFile(archive_path, mode="r") as z:
                    z.extractall(tmp_dir)
            elif suffix == ".rar":
                try:
                    with rarfile.RarFile(archive_path) as rf:
                        rf.extractall(tmp_dir)
                except Exception:
                    # Fallback for educational/test setups: sometimes ".rar" is provided as a ZIP
                    # (or external unrar tool is missing). We still must not crash.
                    if zipfile.is_zipfile(archive_path):
                        with zipfile.ZipFile(archive_path) as zf:
                            zf.extractall(tmp_dir)
                    else:
                        raise
            else:
                return
        except Exception as exc:
            # Important requirement: do not crash on damaged archives.
            logger.warning("Failed to extract archive %s: %s", archive_virtual_path, exc)
            return

        for extracted in tmp_dir.rglob("*"):
            if not extracted.is_file():
                continue
            inner_rel = extracted.relative_to(tmp_dir).as_posix()
            inner_virtual = f"{archive_virtual_path}::{inner_rel}"
            _process_file(extracted, virtual_path=inner_virtual, records=records, seen=seen)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    base_dir = Path(__file__).resolve().parent
    storage_dir = base_dir / "storage"
    out_csv = base_dir / "data.csv"

    storage_dir.mkdir(exist_ok=True)

    records = crawl_storage(storage_dir)
    df = pd.DataFrame.from_records(records)
    df.to_csv(out_csv, index=False, encoding="utf-8")

    print(f"Saved {len(df)} rows to: {out_csv}")


if __name__ == "__main__":
    main()
