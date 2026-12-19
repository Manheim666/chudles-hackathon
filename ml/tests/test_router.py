import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from router import route, train

TEXTS = ["məzuniyyət verilməsi xahiş edirəm"] * 6 + ["diplom arayış transkript"] * 6
LABELS = ["KADRLAR"] * 6 + ["TEDRIS"] * 6
GROUPS = [f"g{i}" for i in range(12)]


class RouteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = train(TEXTS, LABELS, GROUPS)

    def unsure(self):
        return dict(self.bundle, classifier_threshold=1.01)

    def test_confident_classifier_routes_alone(self):
        result = route(dict(self.bundle, classifier_threshold=0.5), "məzuniyyət xahiş", llm=self.fail)
        self.assertEqual((result["label"], result["source"], result["needs_review"]), ("KADRLAR", "classifier", False))

    def test_unsure_classifier_asks_llm(self):
        result = route(self.unsure(), "qəbul", llm=lambda text, examples: ("QEBUL", 0.6))
        self.assertEqual((result["label"], result["source"], result["needs_review"]), ("QEBUL", "llm", False))

    def test_unsure_llm_goes_to_karguzar(self):
        answers = iter([("QEBUL", 0.99), ("TEDRIS", 0.99)])
        result = route(self.unsure(), "qəbul", llm=lambda text, examples: next(answers))
        self.assertTrue(result["needs_review"])

    def test_llm_sees_similar_labelled_letters(self):
        seen = []
        route(self.unsure(), "diplom arayış", llm=lambda text, examples: seen.append(examples) or ("TEDRIS", 0.6))
        self.assertEqual(([label for _, label in seen[0]], seen[1]), (["TEDRIS"] * 4, []))

    def test_llm_down_goes_to_karguzar(self):
        def down(text, examples):
            raise ConnectionRefusedError

        result = route(self.unsure(), "qəbul", llm=down)
        self.assertEqual((result["source"], result["needs_review"]), ("classifier", True))


if __name__ == "__main__":
    unittest.main()
