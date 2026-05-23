import importlib
import sys
import types
import unittest
from unittest.mock import patch

try:
    from fastapi.testclient import TestClient
except ModuleNotFoundError:  # pragma: no cover - environment dependent
    TestClient = None


def load_api_server_module():
    fake_torch = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: False))

    class FakeEmbeddingModel:
        def __init__(self, *args, **kwargs):
            pass

    class FakeReranker:
        def __init__(self, *args, **kwargs):
            pass

    fake_flag_embedding = types.SimpleNamespace(
        BGEM3FlagModel=FakeEmbeddingModel,
        FlagReranker=FakeReranker,
    )
    fake_faiss = types.SimpleNamespace(Index=object, read_index=lambda path: object())
    fake_jieba = types.SimpleNamespace(initialize=lambda: None, cut_for_search=lambda text: text.split())

    for module_name in [
        "api_server",
        "app.resources",
        "app.retrieval",
        "app.storage",
        "app.schemas",
        "app.generation",
    ]:
        sys.modules.pop(module_name, None)

    with patch.dict(
        sys.modules,
        {
            "torch": fake_torch,
            "FlagEmbedding": fake_flag_embedding,
            "faiss": fake_faiss,
            "jieba": fake_jieba,
        },
    ):
        return importlib.import_module("api_server")


@unittest.skipIf(TestClient is None, "fastapi is not installed in the current environment")
class ApiIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api_server = load_api_server_module()

    def setUp(self):
        self.api_server.resources.model = object()
        self.api_server.resources.index = object()
        self.api_server.resources.bm25 = object()
        self.api_server.resources.reranker = object()
        self.api_server.resources.startup_issues = []

    def test_health_endpoint_reports_ok(self):
        with patch.object(self.api_server, "initialize_resources", return_value=self.api_server.resources), patch.object(
            self.api_server, "cleanup_resources", return_value=None
        ):
            with TestClient(self.api_server.app) as client:
                response = client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_chat_endpoint_validates_empty_message(self):
        with patch.object(self.api_server, "initialize_resources", return_value=self.api_server.resources), patch.object(
            self.api_server, "cleanup_resources", return_value=None
        ):
            with TestClient(self.api_server.app) as client:
                response = client.post("/api/chat", json={"message": "   "})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "Message cannot be empty")

    def test_chat_endpoint_returns_sources_and_response(self):
        fake_sources = [{"chunk_id": "doc__000001", "doc_name": "sample.txt", "text": "source text", "score": 0.95}]
        with patch.object(self.api_server, "initialize_resources", return_value=self.api_server.resources), patch.object(
            self.api_server, "cleanup_resources", return_value=None
        ), patch.object(self.api_server, "retrieve_sources", return_value=fake_sources), patch.object(
            self.api_server, "generate_answer", return_value="final answer"
        ):
            with TestClient(self.api_server.app) as client:
                response = client.post("/api/chat", json={"message": "问题"})

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["response"], "final answer")
        self.assertEqual(payload["sources"][0]["chunk_id"], "doc__000001")

    def test_chat_endpoint_returns_503_when_retrieval_not_ready(self):
        with patch.object(self.api_server, "initialize_resources", return_value=self.api_server.resources), patch.object(
            self.api_server, "cleanup_resources", return_value=None
        ), patch.object(self.api_server, "retrieve_sources", side_effect=RuntimeError("not ready")):
            with TestClient(self.api_server.app) as client:
                response = client.post("/api/chat", json={"message": "问题"})

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "not ready")


if __name__ == "__main__":
    unittest.main()
