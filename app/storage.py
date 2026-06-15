from __future__ import annotations

import sqlite3
from pathlib import Path

from app.index_contract import ChunkRecord, load_chunk_records
from config import settings

DOCS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS docs (
    row_id INTEGER PRIMARY KEY,
    chunk_id TEXT NOT NULL UNIQUE,
    doc_name TEXT NOT NULL,
    doc_path TEXT NOT NULL,
    text TEXT NOT NULL
)
"""
EXPECTED_COLUMNS = {"row_id", "chunk_id", "doc_name", "doc_path", "text"}


def is_docs_db_compatible(db_file: Path | None = None) -> bool:
    target = db_file or settings.db_file
    if not target.exists():
        return False

    with sqlite3.connect(target) as conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(docs)")
        columns = {row[1] for row in cursor.fetchall()}
    return EXPECTED_COLUMNS.issubset(columns)


def rebuild_docs_db(records: list[ChunkRecord], db_file: Path | None = None) -> None:
    target = db_file or settings.db_file
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.unlink()

    with sqlite3.connect(target) as conn:
        cursor = conn.cursor()
        cursor.execute(DOCS_TABLE_SQL)
        cursor.executemany(
            "INSERT INTO docs (row_id, chunk_id, doc_name, doc_path, text) VALUES (?, ?, ?, ?, ?)",
            [
                (record.row_id, record.chunk_id, record.doc_name, record.doc_path, record.text)
                for record in records
            ],
        )
        conn.commit()


def ensure_docs_db(chunks_file: Path | None = None, db_file: Path | None = None) -> None:
    target_db = db_file or settings.db_file
    source_chunks = chunks_file or settings.chunks_file
    if is_docs_db_compatible(target_db):
        return
    records = load_chunk_records(source_chunks)
    rebuild_docs_db(records, target_db)


def get_docs_by_row_ids(row_ids: list[int], db_file: Path | None = None) -> dict[int, dict[str, str | int]]:
    if not row_ids:
        return {}

    target = db_file or settings.db_file
    with sqlite3.connect(target) as conn:
        cursor = conn.cursor()
        placeholders = ",".join("?" for _ in row_ids)
        query = (
            f"SELECT row_id, chunk_id, doc_name, doc_path, text FROM docs WHERE row_id IN ({placeholders})"
        )
        cursor.execute(query, row_ids)
        return {
            row[0]: {
                "row_id": row[0],
                "chunk_id": row[1],
                "doc_name": row[2],
                "doc_path": row[3],
                "text": row[4],
            }
            for row in cursor.fetchall()
        }
