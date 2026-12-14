import tempfile
import unittest
from pathlib import Path
from scripts.validate_skills import validate

class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("README.md", "AGENTS.md", "frontend/index.md", "backend/index.md"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# Test\n", encoding="utf-8")
        self.skill = self.root / "skills/example/SKILL.md"
        self.skill.parent.mkdir(parents=True)
        self.skill.write_text("---\nname: example\ndescription: Test skill\n---\n", encoding="utf-8")

    def test_valid(self):
        self.assertEqual(validate(self.root), [])

    def test_name_mismatch(self):
        self.skill.write_text("---\nname: wrong\ndescription: Test\n---\n", encoding="utf-8")
        self.assertTrue(any("invalid name" in e for e in validate(self.root)))

    def test_broken_link(self):
        (self.root / "README.md").write_text("[missing](no.md)", encoding="utf-8")
        self.assertTrue(any("broken relative link" in e for e in validate(self.root)))

    def test_unindexed_reference(self):
        (self.root / "frontend/new.md").write_text("# New", encoding="utf-8")
        self.assertTrue(any("missing new.md" in e for e in validate(self.root)))
