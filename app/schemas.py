from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Source:
    chunk_id: str
    doc_name: str
    text: str
    score: float
