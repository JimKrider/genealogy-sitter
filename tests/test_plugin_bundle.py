import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import sync_gemini_bundle as sgb  # noqa: E402


class TestPluginBundle(unittest.TestCase):
    def test_manifests_and_skill_budgets(self) -> None:
        plugin = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))
        gext = json.loads((REPO_ROOT / "gemini-extension.json").read_text(encoding="utf-8"))
        self.assertEqual(plugin["name"], "genealogy-sitter")
        self.assertEqual(plugin["version"], gext["version"])
        self.assertTrue((REPO_ROOT / plugin["logo"]).is_file())
        self.assertLessEqual(len(plugin["suggestedPrompts"]), 3)

        skill_stems = {p.name for p in (REPO_ROOT / "skills").iterdir() if p.is_dir()}
        cmd_stems = {p.stem for p in (REPO_ROOT / "commands").glob("*.toml")}
        self.assertEqual(skill_stems, cmd_stems)

        for stem in skill_stems:
            size = len((REPO_ROOT / "skills" / stem / "SKILL.md").read_bytes())
            self.assertLessEqual(size, 8192, f"{stem} SKILL.md exceeds 8192 B ({size} B)")

    def test_bundle_parity(self) -> None:
        ver = sgb.verify_bundle(REPO_ROOT, sgb.DEFAULT_REPO, sgb.DEFAULT_BRANCH, sgb.DEFAULT_BUNDLE_DIR)
        self.assertTrue(ver["ok"], ver["errors"])


if __name__ == "__main__":
    unittest.main()
