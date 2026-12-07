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


if __name__ == "__main__":
    unittest.main()
