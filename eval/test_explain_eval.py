import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eval.explain_eval import feature_fidelity, named_features
from eval.make_report_sections import explanation_section


class ExplainEvalTests(unittest.TestCase):
    def test_natural_language_feature_name_is_recognized(self):
        names = named_features("Qualifying for first place and the gap to fastest Q1")

        self.assertIn("quali_position", names)
        self.assertIn("quali_q1_gap_pct", names)

    def test_unknown_feature_identifier_is_counted_as_outside_top_features(self):
        names = named_features("The driver_podium_rate_last20 is important.")

        self.assertIn("unknown:driver_podium_rate_last20", names)

    def test_fidelity_reports_positive_negative_recall_and_extra_names(self):
        result = feature_fidelity(
            {"quali_position", "drv_dnf_rate_last10", "ctx_home_race", "unknown:driver_podium_rate_last20"},
            ["grid_position", "quali_position", "drv_podium_rate_last10", "ctx_field_size"],
            ["drv_dnf_rate_last10", "con_dnf_rate_last10", "quali_q1_gap_pct"],
        )

        self.assertEqual(result["top3_up_recall"], 0.33)
        self.assertEqual(result["top3_down_recall"], 0.33)
        self.assertEqual(result["named_not_top_count"], 2)


class ExplanationReportTests(unittest.TestCase):
    def test_report_summarizes_v2_up_down_and_extra_feature_metrics(self):
        columns = [
            "model", "prompt_version", "top3_up_recall", "top3_down_recall",
            "named_not_top_count", "causal_language", "latency", "fallback", "error",
        ]
        rows = [
            ["example-model", "v2", "0.5", "1.0", "1", "True", "2.0", "False", ""],
            ["example-model", "v2", "0.25", "0.5", "2", "False", "4.0", "False", ""],
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "explain_scored_v2.csv"
            with path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(columns)
                writer.writerows(rows)
            with patch("eval.make_report_sections.EXP_PATH", path):
                report = "\n".join(explanation_section())

        self.assertIn("| `example-model` | 0.38 | 0.75 | 3 | 1/2 | 0/2 | 3.00 |", report)


if __name__ == "__main__":
    unittest.main()
