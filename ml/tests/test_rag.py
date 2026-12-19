import sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chat"))
import rag

CHUNKS = [{"document": "a.docx", "title": "A", "section": "S", "text": "yataqxana haqqı"},
          {"document": "b.docx", "title": "B", "section": "S", "text": "kitabxana saatları"}]


class EmbeddingCacheTest(unittest.TestCase):
    def test_second_build_reads_vectors_from_disk(self):
        calls = []
        def fake_embed(texts):
            calls.append(list(texts))
            return [[float(len(t))] for t in texts]
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(rag, "chunk_folder", lambda folder: [dict(c) for c in CHUNKS]), \
                mock.patch.object(rag, "embed", fake_embed):
            cache = Path(tmp) / "cache.json"
            first = rag.build_index([Path("docs")], cache)
            second = rag.build_index([Path("docs")], cache)
        self.assertEqual(len(calls), 1)
        self.assertEqual([c["vector"] for c in first], [c["vector"] for c in second])

    def test_changed_chunk_is_embedded_again(self):
        calls = []
        def fake_embed(texts):
            calls.append(list(texts))
            return [[1.0] for _ in texts]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(rag, "embed", fake_embed):
            cache = Path(tmp) / "cache.json"
            with mock.patch.object(rag, "chunk_folder", lambda folder: [dict(c) for c in CHUNKS]):
                rag.build_index([Path("docs")], cache)
            changed = [dict(CHUNKS[0]), dict(CHUNKS[1], text="kitabxana yeni saatlar")]
            with mock.patch.object(rag, "chunk_folder", lambda folder: changed):
                rag.build_index([Path("docs")], cache)
        self.assertEqual(calls[1], ["kitabxana yeni saatlar"])


class AnswerTest(unittest.TestCase):
    def test_small_talk_gets_a_greeting_without_retrieval(self):
        with mock.patch.object(rag, "ollama", side_effect=AssertionError("no model call")):
            for question in ["how are you", "Salam!", "Necəsən?", "Sağ ol"]:
                result = rag.answer([], question, "gemma4:e4b")
                self.assertEqual((result["answer"], result["found"], result["sources"]), (rag.SMALL_TALK_REPLY, False, []))

    def test_real_question_is_not_small_talk(self):
        self.assertFalse(rag.is_small_talk("Salam, yataqxana haqqı nə qədərdir?"))

    def test_chat_call_keeps_model_loaded_and_uses_default_context(self):
        payloads = []
        def fake_ollama(path, payload, timeout=600):
            payloads.append(payload)
            if path == "/api/embed":
                return {"embeddings": [[1.0]]}
            return {"message": {"content": "Aylıq 75 manat [1]."}}
        index = [dict(c, vector=[1.0]) for c in CHUNKS]
        with mock.patch.object(rag, "ollama", fake_ollama):
            result = rag.answer(index, "Yataqxana haqqı nə qədərdir?", "gemma4:e4b")
        self.assertEqual(result["sources"][0]["n"], 1)
        self.assertTrue(all(p["keep_alive"] == rag.KEEP_ALIVE for p in payloads))
        self.assertNotIn("num_ctx", payloads[-1]["options"])


if __name__ == "__main__":
    unittest.main()
