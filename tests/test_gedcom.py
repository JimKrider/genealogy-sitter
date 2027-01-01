import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import gps_gedcom as ged  # noqa: E402


class TestGedcom(unittest.TestCase):
    def test_utf8_conc_line_wrapping_and_crlf_limit(self) -> None:
        long_note = ("Hesse-Darmstadt / Müller archival note — " * 12).strip()
        lines = ged.split_utf8_gedcom_lines(1, "NOTE", long_note)
        self.assertGreater(len(lines), 1)
        for ln in lines:
            self.assertLessEqual(len(ln.encode("utf-8")) + 2, 255)

        graph = json.loads((REPO_ROOT / "examples" / "clean_family_graph.json").read_text(encoding="utf-8"))
        ged_txt = ged.json_to_gedcom(graph, tree_name="Clean Test")
        val = ged.validate_gedcom_text(ged_txt)
        self.assertTrue(val["ok"], val["errors"])
        self.assertEqual(val["individuals_count"], 3)

    def test_living_redaction_strips_pii_and_pedigree_collapse_note(self) -> None:
        graph = json.loads((REPO_ROOT / "examples" / "flawed_family_graph.json").read_text(encoding="utf-8"))
        ged_txt = ged.json_to_gedcom(graph, redact_living=True)
        self.assertIn("Living /Example/", ged_txt)
        self.assertNotIn("1992", ged_txt)
        self.assertNotIn("IMG_4821", ged_txt)

        parsed = ged.parse_gedcom("0 HEAD\n1 CHAR UTF-8\n0 @I1@ INDI\n1 NAME Anna /Mueller/\n1 NOTE Ahnentafel: K#8, K#12\n0 @I2@ INDI\n1 NAME Otto /Mueller/\n1 NOTE Brother of K#14\n0 TRLR\n")
        self.assertEqual(parsed["individuals"]["@I1@"]["ahnentafel"], "K#8, K#12")
        self.assertIsNone(parsed["individuals"]["@I2@"]["ahnentafel"])

    def test_parentchild_couple_edges_with_metadata_only_families_and_male_female_sex(self) -> None:
        graph = {
            "nodes": [
                {"id": "P1", "name": "Clara Weber", "sex": "Female", "birth_date": "1880-05-01", "death_date": "1955-02-01", "kekule_num": 1, "is_direct_ancestor": True},
                {"id": "P2", "name": "Heinrich Weber", "sex": "Male", "birth_date": "1852-03-10", "death_date": "1920-09-14", "kekule_num": 2, "is_direct_ancestor": True},
                {"id": "P3", "name": "Maria Becker", "sex": "Female", "birth_date": "1855-07-22", "death_date": "1930-11-04", "kekule_num": 3, "is_direct_ancestor": True},
            ],
            "families": [
                {"family_id": 1, "family_name": "Metadata Only Entry", "notes": "No husb/wife/children keys"}
            ],
            "edges": [
                {"type": "Couple", "source": "P2", "target": "P3", "marriage_date": "1878-06-12"},
                {"type": "ParentChild", "source": "P2", "target": "P1"},
                {"type": "ParentChild", "source": "P3", "target": "P1"},
            ],
        }
        ged_txt = ged.json_to_gedcom(graph, tree_name="Edge Fallback Test")
        val = ged.validate_gedcom_text(ged_txt)
        self.assertTrue(val["ok"], val["errors"])
        self.assertEqual(val["individuals_count"], 3)
        self.assertEqual(val["families_count"], 1)
        self.assertIn("1 SEX M", ged_txt)
        self.assertIn("1 SEX F", ged_txt)
        self.assertIn("Ahnentafel: K#2", ged_txt)

    def test_disconnected_gedcom_zero_families_triggers_warning(self) -> None:
        lines = ["0 HEAD", "1 CHAR UTF-8"]
        for i in range(1, 13):
            lines.extend([f"0 @I{i}@ INDI", f"1 NAME Person{i} /Example/", "1 SEX M"])
        lines.append("0 TRLR")
        val = ged.validate_gedcom_text("\n".join(lines) + "\n")
        self.assertTrue(val["ok"])
        self.assertTrue(any("0 FAM" in w for w in val["warnings"]), val["warnings"])


if __name__ == "__main__":
    unittest.main()
