import unittest

from evoagent import evaluation_harness
from evoagent.evaluation import comparison, dataset, matching


class EvaluationBoundaryTests(unittest.TestCase):
    def test_existing_imports_are_compatible(self):
        self.assertIs(evaluation_harness.dataset_fingerprint, dataset.dataset_fingerprint)
        self.assertIs(evaluation_harness.load_jsonl, dataset.load_jsonl)
        self.assertIs(evaluation_harness.validate_case, dataset.validate_case)
        self.assertIs(evaluation_harness.Match, matching.Match)
        self.assertIs(evaluation_harness.one_to_one_match, matching.one_to_one_match)
        self.assertIs(evaluation_harness.comparison_summary, comparison.comparison_summary)

    def test_dataset_fingerprint_is_independent_of_input_order(self):
        first = {"id": "b", "note": "中文"}
        second = {"note": "hello", "id": "a"}
        self.assertEqual(dataset.dataset_fingerprint([first, second]), dataset.dataset_fingerprint([second, first]))
