from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path


def search(db_path: Path, query: str, *, limit: int = 10) -> list[sqlite3.Row]:
    with sqlite3.connect(db_path) as con:
        con.row_factory = sqlite3.Row
        return list(
            con.execute(
                """
                SELECT
                    rowid,
                    filename,
                    full_path,
                    file_type,
                    file_size,
                    snippet(documents, 4, '[', ']', '...', 12) AS snippet
                FROM documents
                WHERE documents MATCH ?
                ORDER BY bm25(documents)
                LIMIT ?;
                """,
                (query, limit),
            )
        )


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Interactive full-text search (SQLite FTS5)")
    p.add_argument(
        "--db", type=Path, default=Path("documents.db"), help="Path to SQLite DB"
    )
    p.add_argument("--limit", type=int, default=10, help="Max results to show")
    return p.parse_args()


def main() -> None:
    args = _parse_args()
    if not args.db.exists():
        raise SystemExit(
            f"DB not found: {args.db.resolve()}\n"
            "Create it first: python database.py --csv data.csv --db documents.db"
        )

    print("Full-text search. Examples: budget, Москва, университет, fts5")
    print("Press Enter on empty query to exit.\n")

    while True:
        q = input("query> ").strip()
        if not q:
            break

        try:
            rows = search(args.db, q, limit=args.limit)
        except sqlite3.OperationalError as exc:
            print("Query error:", exc)
            continue

        if not rows:
            print("No matches.\n")
            continue

        for i, row in enumerate(rows, start=1):
            print(f"{i}. [{row['file_type']}] {row['filename']} ({row['file_size']} bytes)")
            print(f"   path: {row['full_path']}")
            print(f"   text: {row['snippet']}")
        print()


if __name__ == "__main__":
    main()
