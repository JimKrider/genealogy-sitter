import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import gps_search_and_link as sl  # noqa: E402


class TestSearchAndLink(unittest.TestCase):
    def test_phonetics_and_dialect_expansion(self) -> None:
        self.assertEqual(sl.russell_soundex("Krider"), "K636")
        self.assertEqual(sl.cologne_phonetics("Kreider"), sl.cologne_phonetics("Greider"))
        exp = sl.expand_name_variants("Krider", "Johann Georg", "german_pa_dutch")
        self.assertIn("kreider", exp["surname_variants"])
        self.assertIn("greider", exp["surname_variants"])
        self.assertIn("georg", exp["given_variants"])

    def test_jurisdiction_time_machine(self) -> None:
        res = sl.lookup_historical_jurisdiction("Montgomery County, PA", 1765)
        self.assertEqual(len(res["matches"]), 1)
        self.assertTrue(res["matches"][0]["anachronistic"])
        self.assertIn("Philadelphia", res["matches"][0]["recommended_archive_jurisdiction"])

    def test_fellegi_sunter_match_and_veto(self) -> None:
        match_res = sl.score_record_pair(
            {"surname": "Krider", "given_name": "Johann Georg", "sex": "M", "birth_year": 1732, "place": "Lancaster County, PA", "fan_anchors": ["Maria Weber"]},
            {"surname": "Kreider", "given_name": "Georg", "sex": "M", "birth_year": 1733, "place": "Lancaster, Pennsylvania", "fan_anchors": ["Maria Weber"]},
        )
        self.assertEqual(match_res["decision"], "AUTO_CANDIDATE")
        self.assertGreaterEqual(match_res["probability"], 0.90)

        veto_res = sl.score_record_pair(
            {"surname": "Alden", "given_name": "Henry", "sex": "M", "death_year": 1885},
            {"surname": "Alden", "given_name": "Henry", "sex": "M", "event_year": 1900},
        )
        self.assertEqual(veto_res["decision"], "VETO")

    def test_manifest_fan_window_scanner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mpath = Path(tmp) / "ship.csv"
            mpath.write_text(
                "Passenger,Origin\n"
                "Hans Weber,Baden\n"
                "Georg Kreider,Baden\n"
                "Anna Meyer,Wuerttemberg\n",
                encoding="utf-8",
            )
            scan = sl.scan_manifest_window(mpath, ["Kreider"], window=2)
            self.assertEqual(scan["hit_count"], 1)
            self.assertEqual(len(scan["hits"][0]["neighbors"]), 3)


if __name__ == "__main__":
    unittest.main()
