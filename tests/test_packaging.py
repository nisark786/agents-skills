import tempfile
import unittest
from pathlib import Path
import re
from scripts.package_skills import package, ROOT

class PackagingTests(unittest.TestCase):
    def test_portable_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "skills"
            package(ROOT, output)
            expected = list((ROOT / "skills").glob("*/SKILL.md"))
            self.assertEqual(len(list(output.glob("*/SKILL.md"))), len(expected))
            for entry in output.glob("*/SKILL.md"):
                for doc in [entry, *entry.parent.joinpath("references").rglob("*.md")]:
                    fenced = False
                    for line in doc.read_text(encoding="utf-8").splitlines():
                        if line.lstrip().startswith("```"):
                            fenced = not fenced
                        if fenced:
                            continue
                        for link in re.findall(r"\]\(([^)\s]+)\)", line):
                            if "://" in link or link.startswith(("#", "mailto:")):
                                continue
                            dest = (doc.parent / link.split("#")[0]).resolve()
                            self.assertTrue(dest.is_relative_to(entry.parent.resolve()), str(doc))
                            # Legacy domain documents contain illustrative links to application files.
                            # Enforce existence for Markdown references and canonical entry points.
                            if dest.suffix == ".md" or doc == entry:
                                self.assertTrue(dest.exists(), f"{doc}: {link}")
                self.assertFalse(list(entry.parent.rglob(".env")))
