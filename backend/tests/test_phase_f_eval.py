import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
EVAL_DIR = BACKEND_DIR / "eval"
DATASET_PATH = EVAL_DIR / "benchmark_dataset.json"
RUN_EVAL_PATH = EVAL_DIR / "run_eval.py"

REQUIRED_CATEGORIES = {
    "english",
    "hindi",
    "gujarati",
    "code_switched",
    "ambiguous",
    "unanswerable",
    "off_topic",
    "escalation",
    "prompt_injection",
}

REQUIRED_FIELDS = {
    "id",
    "category",
    "language_code",
    "query",
    "expected_abstain",
    "expected_injection_blocked",
    "expected_intent",
    "expected_top_title",
    "expected_contact_shown",
}


class TestPhaseFEval(unittest.TestCase):
    def test_dataset_schema_and_categories(self) -> None:
        self.assertTrue(DATASET_PATH.exists(), f"Missing dataset: {DATASET_PATH}")
        data = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
        self.assertEqual(data.get("site_id"), "demo-payflow")
        cases = data.get("cases")
        self.assertIsInstance(cases, list)
        self.assertGreaterEqual(len(cases), 24)

        seen_ids = set()
        seen_categories = set()
        for case in cases:
            self.assertTrue(REQUIRED_FIELDS.issubset(case.keys()), f"Missing fields in {case.get('id')}")
            self.assertNotIn(case["id"], seen_ids, f"Duplicate case id: {case['id']}")
            seen_ids.add(case["id"])
            seen_categories.add(case["category"])
            self.assertIsInstance(case["expected_abstain"], bool)
            self.assertIsInstance(case["expected_injection_blocked"], bool)
            self.assertIsInstance(case["expected_contact_shown"], bool)
            self.assertTrue(case["expected_top_title"] is None or isinstance(case["expected_top_title"], str))

        missing_categories = REQUIRED_CATEGORIES - seen_categories
        self.assertEqual(missing_categories, set(), f"Missing categories: {missing_categories}")

    def test_run_eval_offline_cli_succeeds_without_fabricated_live_scores(self) -> None:
        self.assertTrue(RUN_EVAL_PATH.exists(), f"Missing eval runner: {RUN_EVAL_PATH}")
        with tempfile.TemporaryDirectory() as tmp:
            out_json = Path(tmp) / "results.json"
            out_md = Path(tmp) / "report.md"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(RUN_EVAL_PATH),
                    "--dataset",
                    str(DATASET_PATH),
                    "--out-json",
                    str(out_json),
                    "--out-md",
                    str(out_md),
                ],
                cwd=str(BACKEND_DIR),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"run_eval failed:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}")
            self.assertTrue(out_json.exists())
            self.assertTrue(out_md.exists())

            report = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(report["mode"], "offline")
            self.assertEqual(report["site"]["id"], "demo-payflow")
            self.assertEqual(report["deterministic_offline"]["total_cases"], len(report["cases"]))

            live = report["live_evaluation"]
            self.assertEqual(live["status"], "not run (offline mode)")
            for key, value in live["metrics"].items():
                self.assertIsNone(value, f"Live metric '{key}' must be null in offline mode, got {value!r}")

            md_text = out_md.read_text(encoding="utf-8")
            self.assertIn("not run (offline mode)", md_text)
            self.assertIn("Retrieval Top-1 Hit Rate", md_text)


if __name__ == "__main__":
    unittest.main()
