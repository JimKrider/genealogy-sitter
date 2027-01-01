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

    def test_parentchild_edges_kekule_catalog_and_prose_tightening(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            graph_p = Path(tmp) / "graph.json"
            cat_p = Path(tmp) / "sources.json"
            graph_p.write_text(
                '{"nodes": ['
                '{"id": "P1", "name": "Clara Weber", "sex": "Female", "birth_date": "1880-05-01", "death_date": "1955-02-01", "kekule_num": 1, "is_direct_ancestor": true, "confidence": "High", "notes": "Daughter of Heinrich Weber (1852–1920) and Maria Becker [d. 1930]. Buried beside husband Otto (1877–1949) under marker \'WEBER 1877 - 1949 | CLARA 1880 - 1955\'."},'
                '{"id": "P2", "name": "Heinrich Weber", "sex": "Male", "birth_date": "1852-03-10", "death_date": "1920-09-14", "kekule_num": 2, "is_direct_ancestor": true, "confidence": "High"},'
                '{"id": "P3", "name": "Maria Becker", "sex": "Female", "birth_date": "1855-07-22", "death_date": "1930-11-04", "kekule_num": 3, "is_direct_ancestor": true, "confidence": "High"}'
                '], '
                '"families": [{"family_id": 1, "family_name": "Metadata Only"}], '
                '"edges": ['
                '{"type": "Couple", "source": "P2", "target": "P3", "marriage_date": "1878-06-12"},'
                '{"type": "ParentChild", "source": "P2", "target": "P1"},'
                '{"type": "ParentChild", "source": "P3", "target": "P1"}'
                ']}',
                encoding="utf-8",
            )
            cat_p.write_text(
                '{"sources": ['
                '{"source_id": "S1", "title": "1900 U.S. Census", "event_date": "1900-06-01", "linked_people": [{"person_id": "P1"}, {"person_id": "P2"}, {"person_id": "P3"}]},'
                '{"source_id": "S2", "title": "1870 County Deed", "event_date": "1870-04-10", "linked_people": [{"person_id": "P1"}]},'
                '{"source_id": "S3", "title": "1935 Local News Clip", "event_date": "1935-08-12", "linked_people": [{"person_id": "P2"}]},'
                '{"source_id": "S4", "title": "1960 Memorial Obituary Tribute", "event_date": "1960-02-01", "linked_people": [{"person_id": "P2"}]}'
                ']}',
                encoding="utf-8",
            )
            res = gps_gate.run_audit(graph_path=graph_p, sources_catalog_path=cat_p)
            self.assertTrue(res["ok"], res["findings"])
            self.assertEqual(res["summary"]["families"], 1)
            codes = [f["code"] for f in res["findings"]]
            self.assertNotIn("COLLATERAL_DIRECT_FLAG", codes)
            self.assertNotIn("UNSUPPORTED_HIGH_CONFIDENCE", codes)
            self.assertNotIn("PROSE_FIELD_CONTRADICTION", codes)
            # S2 predates P1 birth (1880), S3 is >5 yrs after P2 death (1920), S4 is retrospective obituary (skipped)
            tm_subjects = [f["subject"] for f in res["findings"] if f["code"] == "SOURCE_TIMELINE_MISMATCH"]
            self.assertEqual(sorted(tm_subjects), ["S2/P1", "S3/P2"])


if __name__ == "__main__":
    unittest.main()
