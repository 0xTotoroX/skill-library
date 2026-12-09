import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class SkillStructureTests(unittest.TestCase):
    def test_archive_keeps_the_original_skill_instructions(self):
        self.assertTrue((ROOT / "SKILL.archived.md").exists())
        self.assertEqual(list(ROOT.rglob("SKILL.md")), [])

    def test_sources_hold_the_four_canonical_workflows(self):
        actual = sorted(path.name for path in (ROOT / "sources").iterdir() if path.is_dir())
        self.assertEqual(actual, ["bilibili", "bookmarks", "x-likes", "xhs"])
        for source in actual:
            with self.subTest(source=source):
                self.assertTrue((ROOT / "sources" / source / "WORKFLOW.md").exists())

    def test_root_agent_metadata_exists(self):
        self.assertTrue((ROOT / "agents" / "openai.yaml").exists())


if __name__ == "__main__":
    unittest.main()
