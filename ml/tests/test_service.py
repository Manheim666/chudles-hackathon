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

    def test_health(self):
        self.assertEqual(self.client.get("/health").json()["status"], "ok")


if __name__ == "__main__":
    unittest.main()
