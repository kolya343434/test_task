from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

import pandas as pd

FTS_TABLE_SQL = """
CREATE VIRTUAL TABLE IF NOT EXISTS documents
USING fts5(
    filename UNINDEXED,
    full_path UNINDEXED,
    file_type UNINDEXED,
    file_size UNINDEXED,
    extracted_text
);
""".strip()


def create_db(db_path: Path, *, recreate: bool = False) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as con:
        if recreate:
            con.execute("DROP TABLE IF EXISTS documents;")
        try:
            con.execute(FTS_TABLE_SQL)
        except sqlite3.OperationalError as exc:
            raise RuntimeError(
                "SQLite build does not support FTS5. "
                "Please use Python with SQLite compiled with FTS5."
            ) from exc


def import_csv(csv_path: Path, db_path: Path, *, recreate: bool = False) -> int:
    """Import crawler output (data.csv) into SQLite FTS5. Returns inserted rows."""
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    create_db(db_path, recreate=recreate)
    df = pd.read_csv(csv_path)

    required_cols = ["filename", "full_path", "file_type", "file_size", "extracted_text"]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"CSV missing required columns: {missing}")

    df = df[required_cols].fillna("")
    rows = [
        (
            str(r.filename),
            str(r.full_path),
            str(r.file_type),
            int(r.file_size) if str(r.file_size).strip() != "" else 0,
            str(r.extracted_text),
        )
        for r in df.itertuples(index=False)
    ]

    with sqlite3.connect(db_path) as con:
        con.executemany(
            "INSERT INTO documents(filename, full_path, file_type, file_size, extracted_text) "
            "VALUES (?, ?, ?, ?, ?);",
            rows,
        )
        con.commit()

    return len(rows)


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Create SQLite FTS5 DB and import data.csv")
    p.add_argument("--csv", type=Path, default=Path("data.csv"), help="Path to data.csv")
    p.add_argument(
        "--db", type=Path, default=Path("documents.db"), help="Path to SQLite DB file"
    )
    p.add_argument(
        "--recreate",
        action="store_true",
        help="Drop and recreate the FTS table before import",
    )
    return p.parse_args()


def main() -> None:
    args = _parse_args()
    inserted = import_csv(args.csv, args.db, recreate=args.recreate)
    print(f"Imported {inserted} rows into: {args.db.resolve()}")


if __name__ == "__main__":
    main()
