import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import gps_cas_sync as cas  # noqa: E402
import gps_gedcom as ged  # noqa: E402


class TestGedcomAndCas(unittest.TestCase):
    def test_utf8_conc_line_wrapping_and_roundtrip(self) -> None:
        long_note = ("Baden-Württemberg / Müller lineage note — " * 12).strip()
        lines = ged.split_utf8_gedcom_lines(1, "NOTE", long_note)
        self.assertGreater(len(lines), 1)
        for ln in lines:
            self.assertLessEqual(len(ln.encode("utf-8")), ged.MAX_GEDCOM_LINE_BYTES)

        graph = json.loads((REPO_ROOT / "examples" / "clean_family_graph.json").read_text(encoding="utf-8"))
        ged_txt = ged.json_to_gedcom(graph, tree_name="Clean Test")
        val = ged.validate_gedcom_text(ged_txt)
        self.assertTrue(val["ok"], val["errors"])
        self.assertEqual(val["individuals_count"], 3)

    def test_living_redaction_strips_pii(self) -> None:
        graph = json.loads((REPO_ROOT / "examples" / "flawed_family_graph.json").read_text(encoding="utf-8"))
        ged_txt = ged.json_to_gedcom(graph, redact_living=True)
        self.assertIn("Living /Example/", ged_txt)
        self.assertNotIn("1992", ged_txt)
        self.assertNotIn("IMG_4821", ged_txt)

    def test_cas_lock_and_batch_planner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            canon = tmp_p / "graph.json"
            canon.write_text('{"nodes": []}', encoding="utf-8")
            lock_f = tmp_p / "sync_lock.json"
            init_res = cas.init_lock(lock_f, canon)
            self.assertTrue(init_res["ok"])
            sha = init_res["lock"]["canonical_sha256"]

            acq = cas.acquire_lock(lock_f, "agent-a", expected_sha256=sha, ttl_sec=60, canonical=canon)
            self.assertTrue(acq["ok"])
            clash = cas.acquire_lock(lock_f, "agent-b", expected_sha256=sha, ttl_sec=60, canonical=canon)
            self.assertFalse(clash["ok"])
            rel = cas.release_lock(lock_f, "agent-a", canonical=canon)
            self.assertTrue(rel["ok"])

        plan = cas.plan_image_batches(["a.png", "b.png", "c.png", "d.png", "e.png"], max_per_batch=4)
        self.assertEqual(plan["batch_count"], 2)
        self.assertEqual(len(plan["batches"][0]), 4)


if __name__ == "__main__":
    unittest.main()
