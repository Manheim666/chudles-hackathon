import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import math

from router import code_confidence, route, route_images, train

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

    def test_unsure_classifier_asks_llm_once(self):
        calls = []
        result = route(self.unsure(), "qəbul", llm=lambda text, examples: calls.append(text) or ("QEBUL", 0.995))
        self.assertEqual((result["label"], result["source"], result["needs_review"], len(calls)), ("QEBUL", "llm", False, 1))

    def test_unsure_llm_goes_to_karguzar(self):
        result = route(dict(self.unsure(), llm_threshold=0.9), "qəbul", llm=lambda text, examples: ("QEBUL", 0.89))
        self.assertEqual((result["label"], result["source"], result["needs_review"]), ("QEBUL", "llm", True))

    def test_llm_sees_similar_labelled_letters(self):
        seen = []
        route(self.unsure(), "diplom arayış", llm=lambda text, examples: seen.append(examples) or ("TEDRIS", 0.95))
        self.assertEqual([label for _, label in seen[0]], ["TEDRIS"] * 4)

    def test_llm_down_goes_to_karguzar(self):
        def down(text, examples):
            raise ConnectionRefusedError

        result = route(self.unsure(), "qəbul", llm=down)
        self.assertEqual((result["source"], result["needs_review"]), ("classifier", True))

    def test_image_is_classified_by_the_llm(self):
        seen = []
        def vision(text, examples, images=()):
            seen.append((text, examples, images))
            return "TEDRIS", 0.995

        result = route_images(self.bundle, ["aW1n"], llm=vision)
        self.assertEqual(seen, [("", [], ["aW1n"])])
        self.assertEqual((result["label"], result["source"], result["needs_review"]), ("TEDRIS", "llm", False))

    def test_unsure_image_goes_to_karguzar(self):
        result = route_images(self.bundle, ["aW1n"], llm=lambda text, examples, images=(): ("TEDRIS", 0.5))
        self.assertEqual((result["label"], result["needs_review"]), ("TEDRIS", True))

    def test_image_with_llm_down_goes_to_karguzar_without_label(self):
        def down(text, examples, images=()):
            raise TimeoutError

        result = route_images(self.bundle, ["aW1n"], llm=down)
        self.assertEqual((result["label"], result["needs_review"], result["top_k"]), (None, True, []))


class CodeConfidenceTest(unittest.TestCase):
    def test_confidence_is_read_at_the_department_value(self):
        tokens = ['{"', 'xahis', '":"', 'TEDRIS', ' arayış', '","', 'department', '":"', 'TEDRIS', '"}']
        logprobs = [math.log(0.5)] * len(tokens)
        logprobs[8] = math.log(0.97)
        reply = {"response": "".join(tokens), "logprobs": [{"token": t, "logprob": l} for t, l in zip(tokens, logprobs)]}
        self.assertAlmostEqual(code_confidence(reply, "TEDRIS"), 0.97)


if __name__ == "__main__":
    unittest.main()
