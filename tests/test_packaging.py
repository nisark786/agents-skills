import tempfile
import unittest
from pathlib import Path
from scripts.package_skills import package, stage_antigravity, stage_workspace, local_links, ROOT

class PackagingTests(unittest.TestCase):
    def test_portable_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "skills"
            package(ROOT, output)
            expected = list((ROOT / "skills").glob("*/SKILL.md"))
            self.assertEqual(len(list(output.glob("*/SKILL.md"))), len(expected))
            for entry in output.glob("*/SKILL.md"):
                for doc in [entry, *entry.parent.joinpath("references").rglob("*.md")]:
                    for link in local_links(doc.read_text(encoding="utf-8")):
                        if "://" in link or link.startswith(("#", "mailto:")):
                            continue
                        dest = (doc.parent / link.split("#")[0]).resolve()
                        if dest.suffix == ".md" or doc == entry:
                            self.assertTrue(dest.is_relative_to(entry.parent.resolve()), str(doc))
                            self.assertTrue(dest.exists(), f"{doc}: {link}")
                self.assertFalse(list(entry.parent.rglob(".env")))
                for link in local_links(entry.read_text()):
                    if link.startswith("references/"):
                        self.assertEqual(len(Path(link).parts), 2)
            self.assertLess(len(list((output / "requirements-engineering" / "references").glob("*.md"))), 15)

    def test_shared_install_is_complete_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "workspace"
            stage_workspace(ROOT, output)
            installed = output / ".agents" / "skills"
            expected = {p.parent.name for p in ROOT.glob("skills/*/SKILL.md")}
            self.assertEqual({p.parent.name for p in installed.glob("*/SKILL.md")}, expected)
            self.assertEqual((output / "AGENTS.md").read_bytes(), (ROOT / "AGENTS.md").read_bytes())
            self.assertFalse((output / ".agents" / "rules").exists())
            self.assertTrue(all(f.suffix == ".md" for f in output.rglob("*") if f.is_file()))
            (output / "AGENTS.md").write_text("keep me")
            with self.assertRaises(FileExistsError):
                stage_workspace(ROOT, output)
            self.assertEqual((output / "AGENTS.md").read_text(), "keep me")

    def test_antigravity_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "workspace"
            stage_antigravity(ROOT, output)
            rule = output / ".agents/rules/principal-engineering.md"
            self.assertTrue(rule.read_text().startswith("---\ntrigger: always_on\n---"))
            self.assertEqual(len(list((output / ".agents/skills").glob("*/SKILL.md"))), 18)
            with self.assertRaises(FileExistsError):
                stage_antigravity(ROOT, output)
