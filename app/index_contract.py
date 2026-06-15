from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ChunkRecord:
    row_id: int
    chunk_id: str
    doc_name: str
    doc_path: str
    text: str


def load_chunk_records(chunks_file: Path) -> list[ChunkRecord]:
    records: list[ChunkRecord] = []
    seen_chunk_ids: set[str] = set()

    with chunks_file.open("r", encoding="utf-8") as source:
        for row_id, line in enumerate(source):
            if not line.strip():
                continue
            item = json.loads(line)
            chunk_id = str(item["chunk_id"]).strip()
            if not chunk_id:
                raise ValueError(f"Chunk at row {row_id} is missing chunk_id")
            if chunk_id in seen_chunk_ids:
                raise ValueError(f"Duplicate chunk_id detected: {chunk_id}")
            seen_chunk_ids.add(chunk_id)
            records.append(
                ChunkRecord(
                    row_id=row_id,
                    chunk_id=chunk_id,
                    doc_name=item["doc_name"],
                    doc_path=item.get("doc_path", item["doc_name"]),
                    text=item["text"],
                )
            )

    return records


def build_metadata(records: list[ChunkRecord]) -> list[dict[str, str | int]]:
    return [
        {
            "row_id": record.row_id,
            "chunk_id": record.chunk_id,
            "doc_name": record.doc_name,
            "doc_path": record.doc_path,
        }
        for record in records
    ]
