import unittest

from app.generation import generate_answer
from app.schemas import Source


class GenerationTests(unittest.TestCase):
    def test_generate_answer_without_sources_returns_default_message(self):
        self.assertEqual(generate_answer("test", []), "抱歉，知识库中没有找到相关信息。")

    def test_generate_answer_without_llm_key_falls_back_to_snippet(self):
        source = Source(chunk_id="doc__000000", doc_name="doc.txt", text="abc" * 300, score=0.9)
        result = generate_answer("问题", [source])
        self.assertIn("LLM 未配置", result)
        self.assertIn("doc.txt", result)


if __name__ == "__main__":
    unittest.main()
