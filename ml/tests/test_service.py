import os, sys, tempfile, unittest
from pathlib import Path

import joblib
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from router import train

TEXTS = ["məzuniyyət verilməsi xahiş edirəm"] * 6 + ["diplom arayış transkript"] * 6
LABELS = ["KADRLAR"] * 6 + ["TEDRIS"] * 6


class ServiceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bundle = dict(train(TEXTS, LABELS, [f"g{i}" for i in range(12)]), classifier_threshold=0.5, commit="test")
        cls.tmp = tempfile.TemporaryDirectory()
        path = Path(cls.tmp.name) / "router.joblib"
        joblib.dump(bundle, path)
        os.environ["ROUTER_BUNDLE"] = str(path)
        import service
        cls.client = TestClient(service.app)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_classify_returns_contract_fields(self):
        body = self.client.post("/classify", json={"text": "Məzuniyyət xahiş edirəm"}).json()
        self.assertEqual((body["label"], body["name"], body["source"], body["model_version"]),
                         ("KADRLAR", "İnsan resursları şöbəsi", "classifier", "test"))
        self.assertEqual(len(body["top_k"]), 2)

    def test_empty_text_is_rejected(self):
        self.assertEqual(self.client.post("/classify", json={"text": ""}).status_code, 422)
        self.assertEqual(self.client.post("/classify", json={"text": "  ", "images": []}).status_code, 422)

    def test_admin_thresholds_replace_the_bundle_defaults_for_one_request(self):
        import service
        real, seen = service.route, []
        service.route = lambda bundle, text: seen.append(bundle) or {"label": "KADRLAR", "confidence": 0.6,
                                                                     "source": "classifier", "needs_review": False, "top_k": []}
        try:
            self.client.post("/classify", json={"text": "məzuniyyət", "classifier_threshold": 0.8, "llm_threshold": 0.9})
            self.client.post("/classify", json={"text": "məzuniyyət"})
        finally:
            service.route = real
        self.assertEqual((seen[0]["classifier_threshold"], seen[0]["llm_threshold"]), (0.8, 0.9))
        self.assertEqual(seen[1]["classifier_threshold"], 0.5)
        self.assertEqual(self.client.post("/classify", json={"text": "x", "llm_threshold": 1.5}).status_code, 422)
        self.assertEqual(self.client.get("/health").json()["classifier_threshold"], 0.5)

    def test_images_without_text_go_to_the_vision_route(self):
        import service
        real = service.route_images
        service.route_images = lambda bundle, images: {"label": "TEDRIS", "confidence": 0.97, "source": "llm",
                                                      "needs_review": False, "top_k": [], "seen": images}
        try:
            body = self.client.post("/classify", json={"text": "", "images": ["aW1n"]}).json()
        finally:
            service.route_images = real
        self.assertEqual((body["label"], body["name"], body["seen"]), ("TEDRIS", "Tədris şöbəsi", ["aW1n"]))

    def test_chat_returns_answer_with_sources(self):
        import service
        reply = {"answer": "Aylıq 75 manat [1].", "found": True, "retrieved": ["yataqxana.docx"],
                 "sources": [{"n": 1, "document": "yataqxana.docx", "title": "Yataqxana", "section": "Ödəniş", "excerpt": "75"}]}
        service.CHAT_DOCS = [Path("docs")]
        service.chat_index = lambda: ["chunk"]
        service.chat_answer = lambda index, question, model: reply
        body = self.client.post("/chat", json={"question": "Yataqxana neçəyədir?"}).json()
        self.assertEqual((body["answer"], body["found"], body["sources"][0]["n"], body["model"]),
                         ("Aylıq 75 manat [1].", True, 1, service.CHAT_MODEL))
        self.assertNotIn("retrieved", body)

    def test_chat_rejects_empty_and_long_questions(self):
        self.assertEqual(self.client.post("/chat", json={"question": ""}).status_code, 422)
        self.assertEqual(self.client.post("/chat", json={"question": "a" * 1001}).status_code, 422)

    def test_chat_is_503_when_llm_is_down(self):
        import service
        service.CHAT_DOCS = [Path("docs")]
        service.chat_index = lambda: ["chunk"]
        def down(index, question, model):
            raise OSError("connection refused")
        service.chat_answer = down
        response = self.client.post("/chat", json={"question": "Kitabxana saat neçədə açılır?"})
        self.assertEqual(response.status_code, 503)
        self.assertIn("Çatbot", response.json()["detail"])

    def test_chat_says_it_is_preparing_while_the_index_builds(self):
        import service
        service.CHAT_DOCS = [Path("docs")]
        service.INDEX_WAIT_S = 0
        with service.index_lock:
            response = self.client.post("/chat", json={"question": "Kitabxana saat neçədə açılır?"})
        self.assertEqual((response.status_code, response.json()["detail"]), (503, service.CHAT_WARMING))

    def test_health(self):
        self.assertEqual(self.client.get("/health").json()["status"], "ok")


if __name__ == "__main__":
    unittest.main()
