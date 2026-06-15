import shutil
import tempfile
import unittest
from pathlib import Path

from app.index_contract import ChunkRecord
from app.storage import get_docs_by_row_ids, is_docs_db_compatible, rebuild_docs_db


class WorkspaceTempDirMixin:
    def create_temp_dir(self) -> Path:
        base_dir = Path(__file__).resolve().parent / ".tmp"
        base_dir.mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(dir=base_dir))


class StorageTests(unittest.TestCase, WorkspaceTempDirMixin):
    def test_rebuild_docs_db_creates_expected_schema(self):
        tmp = self.create_temp_dir()
        try:
            db_file = tmp / "docs.db"
            records = [
                ChunkRecord(0, "doc__000000", "doc.txt", "nested/doc.txt", "alpha"),
                ChunkRecord(1, "doc__000001", "doc.txt", "nested/doc.txt", "beta"),
            ]

            rebuild_docs_db(records, db_file)
            self.assertTrue(is_docs_db_compatible(db_file))
            docs = get_docs_by_row_ids([1, 0], db_file)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

        self.assertEqual(docs[0]["chunk_id"], "doc__000000")
        self.assertEqual(docs[1]["text"], "beta")


if __name__ == "__main__":
    unittest.main()
