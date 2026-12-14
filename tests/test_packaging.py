import tempfile
import unittest
from pathlib import Path
import re
from scripts.package_skills import package, ROOT

class PackagingTests(unittest.TestCase):
    def test_portable_entry_points(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "skills"
            package(ROOT, output)
            expected = list((ROOT / "skills").glob("*/SKILL.md"))
            self.assertEqual(len(list(output.glob("*/SKILL.md"))), len(expected))
            for skill in output.glob("*/SKILL.md"):
                for link in re.findall(r"\]\(([^)\s]+)\)", skill.read_text()):
                    if "://" in link or link.startswith("#"):
                        continue
                    dest = (skill.parent / link.split("#")[0]).resolve()
                    self.assertTrue(dest.is_relative_to(skill.parent.resolve()))
                    self.assertTrue(dest.exists(), str(dest))
