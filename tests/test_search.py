import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import gps_search as gs  # noqa: E402


class TestSearch(unittest.TestCase):
    def test_phonetics_and_dialect_expansion(self) -> None:
        self.assertEqual(gs.russell_soundex("Ashcraft"), "A261")
        self.assertEqual(gs.russell_soundex("Burroughs"), "B620")
        self.assertEqual(gs.cologne_phonetics("Müller-Lüdenscheidt"), "65752682")
        self.assertEqual(gs.cologne_phonetics("Schmidt"), "862")
        self.assertEqual(gs.cologne_phonetics("Schmid"), "862")
        self.assertEqual(gs.cologne_phonetics("Xaver"), "4837")
        self.assertEqual(gs.cologne_phonetics("Maxs"), "648")

        exp = gs.expand_name_variants("Mueller", "Johann Friedrich", "german_pa_dutch")
        self.assertIn("miller", exp["surname_variants"])
        self.assertIn("frederick", exp["given_variants"])

        thomas_exp = gs.expand_name_variants("Smith", "Thomas")
        self.assertNotIn("gaetano", thomas_exp["given_variants"])

    def test_jurisdiction_time_machine(self) -> None:
        res = gs.lookup_historical_jurisdiction("Charleston, West Virginia", 1840)
        self.assertEqual(len(res["matches"]), 1)
        self.assertTrue(res["matches"][0]["anachronistic"])
        self.assertIn("Virginia", res["matches"][0]["recommended_archive_jurisdiction"])

        # Territory & County false-positive guards
        self.assertEqual(gs.lookup_historical_jurisdiction("Vincennes, Indiana Territory", 1805)["matches"], [])
        self.assertEqual(gs.lookup_historical_jurisdiction("Dublin, Ireland", 1750)["matches"], [])
        self.assertEqual(gs.lookup_historical_jurisdiction("Bronx, New York", 1905)["matches"], [])

        # Expanded historical jurisdictions (Canada, PA, German Empire)
        ont = gs.lookup_historical_jurisdiction("Toronto, Ontario", 1850)
        self.assertTrue(any(m["anachronistic"] and "Canada West" in m["recommended_archive_jurisdiction"] for m in ont["matches"]))
        mont = gs.lookup_historical_jurisdiction("Montgomery County, PA", 1775)
        self.assertTrue(any(m["anachronistic"] and "Philadelphia" in m["recommended_archive_jurisdiction"] for m in mont["matches"]))
        ger = gs.lookup_historical_jurisdiction("Berlin, German Empire", 1840)
        self.assertTrue(any(m["anachronistic"] for m in ger["matches"]))

    def test_fellegi_sunter_match_veto_and_guards(self) -> None:
        match_res = gs.score_record_pair(
            {"surname": "Mueller", "given_name": "Johann Friedrich", "sex": "M", "birth_year": 1820, "place": "Albemarle County, Virginia", "fan_anchors": ["Clara Bennett"]},
            {"surname": "Miller", "given_name": "Frederick", "sex": "M", "birth_year": 1821, "place": "Albemarle, Virginia", "fan_anchors": ["Clara Bennett"]},
        )
        self.assertEqual(match_res["decision"], "AUTO_CANDIDATE")
        self.assertGreaterEqual(match_res["probability"], 0.90)

        # GPS 1.1: surname + county alone cannot become AUTO_CANDIDATE
        surname_county = gs.score_record_pair(
            {"surname": "Miller", "place": "Albemarle County, Virginia"},
            {"surname": "Miller", "place": "Albemarle County, Virginia"},
        )
        self.assertNotEqual(surname_county["decision"], "AUTO_CANDIDATE")

        # Distinct Rufname brothers must not auto-match
        brothers = gs.score_record_pair(
            {"surname": "Mueller", "given_name": "Johann Friedrich", "sex": "M", "birth_year": 1820, "place": "Albemarle County, Virginia"},
            {"surname": "Mueller", "given_name": "Johann Michael", "sex": "M", "birth_year": 1822, "place": "Albemarle County, Virginia"},
        )
        self.assertLess(brothers["breakdown"]["given_name"], 0.0)

        # Symmetric post-mortem VETO
        a = {"surname": "Carter", "given_name": "Henry", "sex": "M", "death_year": 1885}
        b = {"surname": "Carter", "given_name": "Henry", "sex": "M", "event_year": 1900}
        self.assertEqual(gs.score_record_pair(a, b)["decision"], "VETO")
        self.assertEqual(gs.score_record_pair(b, a)["decision"], "VETO")


if __name__ == "__main__":
    unittest.main()
