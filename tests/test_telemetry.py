import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import gps_gate  # noqa: E402
import gps_gedcom  # noqa: E402
import gps_search  # noqa: E402
import gps_telemetry as tel  # noqa: E402


class TestTelemetry(unittest.TestCase):
    def test_cli_auto_logging_and_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "runs.jsonl"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_gate = gps_gate.main([
                    "--input",
                    str(REPO_ROOT / "examples" / "clean_family_tree.ged"),
                    "--strict",
                    "--json",
                    "--ledger",
                    str(ledger),
                ])
                rc_ged = gps_gedcom.main([
                    "--validate",
                    "--input",
                    str(REPO_ROOT / "examples" / "clean_family_tree.ged"),
                    "--strict",
                    "--json",
                    "--ledger",
                    str(ledger),
                ])
                rc_search = gps_search.main([
                    "--jurisdiction-lookup",
                    "Charleston, West Virginia",
                    "--year",
                    "1840",
                    "--json",
                    "--ledger",
                    str(ledger),
                ])
                # Verify --no-log does not add a 4th row
                rc_nolog = gps_gate.main([
                    "--input",
                    str(REPO_ROOT / "examples" / "clean_family_graph.json"),
                    "--no-log",
                    "--ledger",
                    str(ledger),
                ])
            self.assertEqual(rc_gate, 0)
            self.assertEqual(rc_ged, 0)
            self.assertEqual(rc_search, 0)
            self.assertEqual(rc_nolog, 0)

            summary = tel.summarize_runs(ledger)
            self.assertEqual(summary["total_runs"], 3)
            self.assertEqual(summary["by_tool"], {"gps_gate": 1, "gps_gedcom": 1, "gps_search": 1})
            self.assertEqual(summary["by_status"]["PASS"], 2)
            self.assertEqual(summary["by_status"]["WARN"], 1)

    def test_formula_sanitization_and_sheet_id_parser(self) -> None:
        self.assertEqual(tel.sanitize_cell("=HYPERLINK(\"http://x\")"), "'=HYPERLINK(\"http://x\")")
        self.assertEqual(tel.sanitize_cell("+123"), "'+123")
        self.assertEqual(tel.sanitize_cell("clean_value"), "clean_value")
        self.assertEqual(
            tel.parse_sheet_id("https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz012345/edit#gid=0"),
            "1AbCdEfGhIjKlMnOpQrStUvWxYz012345",
        )
        with self.assertRaises(ValueError):
            tel.parse_sheet_id("not-a-valid-sheet")

    def test_repo_config_link_and_resolve(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            saved = tel.save_link_config(
                scope="repo",
                workspace_root=root,
                sheet_id="1AbCdEfGhIjKlMnOpQrStUvWxYz012345",
                webhook_url="https://script.google.com/macros/s/example/exec",
            )
            self.assertTrue(saved.is_file())
            cfg = tel.resolve_config(root)
            self.assertEqual(cfg["sheet_id"], "1AbCdEfGhIjKlMnOpQrStUvWxYz012345")
            self.assertEqual(cfg["webhook_url"], "https://script.google.com/macros/s/example/exec")
            raw = json.loads(saved.read_text(encoding="utf-8"))
            self.assertIn("sheet_id", raw)


if __name__ == "__main__":
    unittest.main()
