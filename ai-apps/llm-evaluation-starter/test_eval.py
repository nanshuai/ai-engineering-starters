import unittest

from main import check, evaluate, regressions


class EvalTest(unittest.TestCase):
    def test_cases(self):
        self.assertEqual(
            check({"contains": ["yes"], "excludes": ["no"]}, "no"), ["contains", "excludes"]
        )
        self.assertRaises(ValueError, evaluate, [], {}, None)

    def test_regression(self):
        cases = [{"id": "a", "equals": "ok"}, {"id": "b", "equals": "ok"}]
        results = evaluate(
            cases, {"a": "", "b": ""}, lambda name, _, c: ("ok" if name == c["id"] else "no", 3)
        )
        self.assertEqual(regressions(results, "a", "b"), ["a"])
        self.assertEqual(results["b"]["tokens"], 6)
