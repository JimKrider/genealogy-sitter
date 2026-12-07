import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import gps_gate  # noqa: E402


class TestGpsGate(unittest.TestCase):
    def test_clean_gedcom_passes_strict(self) -> None:
        res = gps_gate.run_audit(gedcom_path=REPO_ROOT / "examples" / "clean_family_tree.ged")
        self.assertTrue(res["ok"], res["findings"])
        self.assertEqual(res["summary"]["blockers"], 0)
        self.assertEqual(res["summary"]["majors"], 0)

    def test_clean_graph_passes_strict(self) -> None:
        res = gps_gate.run_audit(graph_path=REPO_ROOT / "examples" / "clean_family_graph.json")
        self.assertTrue(res["ok"], res["findings"])
        self.assertEqual(res["summary"]["blockers"], 0)
        self.assertEqual(res["summary"]["majors"], 0)

    def test_flawed_graph_catches_all_planted_defects(self) -> None:
        res = gps_gate.run_audit(
            graph_path=REPO_ROOT / "examples" / "flawed_family_graph.json",
            public_mode=True,
        )
        self.assertFalse(res["ok"])
        codes = {f["code"] for f in res["findings"]}
        expected_codes = {
            "AHNENTAFEL_MATH",
            "K_NONE_LITERAL",
            "COLLATERAL_DIRECT_FLAG",
            "SEX_ROLE_MISMATCH",
            "AHNENTAFEL_PARITY",
            "POSTHUMOUS_MARRIAGE",
            "UNDERAGE_MARRIAGE",
            "MATERNAL_AGE_BOUND",
            "PATERNAL_AGE_BOUND",
            "POSTHUMOUS_PATERNAL_BIRTH",
            "IMPOSSIBLE_SIBLING_SPACING",
            "JURISDICTION_ANACHRONISM",
            "CROWD_TREE_HIGH_CONFIDENCE",
            "PROSE_FIELD_CONTRADICTION",
            "LIVING_NAME_UNREDACTED",
            "LIVING_DOB_UNREDACTED",
            "LIVING_SECONDARY_SURFACE_LEAK",
            "SSN_PATTERN_LEAK",
            "RAW_CAMERA_EXIF_FILENAME",
        }
        missing = expected_codes - codes
        self.assertEqual(missing, set(), f"Missed defect codes: {missing}")

    def test_flawed_gedcom_catches_core_defects(self) -> None:
        res = gps_gate.run_audit(gedcom_path=REPO_ROOT / "examples" / "flawed_family_tree.ged")
        self.assertFalse(res["ok"])
        codes = {f["code"] for f in res["findings"]}
        self.assertIn("POSTHUMOUS_MARRIAGE", codes)
        self.assertIn("IMPOSSIBLE_SIBLING_SPACING", codes)
        self.assertIn("JURISDICTION_ANACHRONISM", codes)

    def test_regression_k_parser_date_bounds_and_secondary_leak(self) -> None:
        self.assertEqual(gps_gate.parse_k_numbers("K#2 (born 1812)"), ([2], False))
        self.assertEqual(gps_gate.parse_k_numbers(True), ([], False))
        self.assertEqual(gps_gate.parse_date_info("~ 1850-05-10")[2], "APPROX")
        self.assertEqual(gps_gate.parse_date_info("12 FEB 1731/32")[1], 1732)

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "leak.json"
            p.write_text(
                '{"nodes": [{"id": "P1", "name": "Living Example", "is_living": true}], '
                '"families": [{"id": "F1", "notes": "Born 1995-03-10"}]}',
                encoding="utf-8",
            )
            res = gps_gate.run_audit(graph_path=p, public_mode=True)
            codes = {f["code"] for f in res["findings"]}
            self.assertIn("LIVING_SECONDARY_SURFACE_LEAK", codes)


if __name__ == "__main__":
    unittest.main()
