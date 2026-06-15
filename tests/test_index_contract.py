import shutil
import tempfile
import unittest
from pathlib import Path

from app.index_contract import build_metadata, load_chunk_records


class WorkspaceTempDirMixin:
    def create_temp_dir(self) -> Path:
        base_dir = Path(__file__).resolve().parent / ".tmp"
        base_dir.mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(dir=base_dir))


class IndexContractTests(unittest.TestCase, WorkspaceTempDirMixin):
    def test_load_chunk_records_assigns_sequential_row_ids(self):
        tmp = self.create_temp_dir()
        try:
            chunks_file = tmp / "chunks.jsonl"
            chunks_file.write_text(
                '\n'.join(
                    [
                        '{"chunk_id":"doc__000000","doc_name":"doc.txt","doc_path":"doc.txt","text":"a"}',
                        '{"chunk_id":"doc__000001","doc_name":"doc.txt","doc_path":"doc.txt","text":"b"}',
                    ]
                ),
                encoding="utf-8",
            )

            records = load_chunk_records(chunks_file)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

        self.assertEqual([record.row_id for record in records], [0, 1])
        self.assertEqual(records[0].chunk_id, "doc__000000")
        self.assertEqual(records[1].doc_path, "doc.txt")

    def test_build_metadata_excludes_chunk_text(self):
        tmp = self.create_temp_dir()
        try:
            chunks_file = tmp / "chunks.jsonl"
            chunks_file.write_text(
                '{"chunk_id":"doc__000000","doc_name":"doc.txt","doc_path":"doc.txt","text":"payload"}',
                encoding="utf-8",
            )
            records = load_chunk_records(chunks_file)
            metadata = build_metadata(records)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

        self.assertEqual(metadata[0]["chunk_id"], "doc__000000")
        self.assertNotIn("text", metadata[0])

    def test_duplicate_chunk_id_raises(self):
        tmp = self.create_temp_dir()
        try:
            chunks_file = tmp / "chunks.jsonl"
            chunks_file.write_text(
                '\n'.join(
                    [
                        '{"chunk_id":"dup","doc_name":"a.txt","doc_path":"a.txt","text":"a"}',
                        '{"chunk_id":"dup","doc_name":"b.txt","doc_path":"b.txt","text":"b"}',
                    ]
                ),
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                load_chunk_records(chunks_file)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
