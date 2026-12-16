import unittest
from pathlib import Path
from scripts.package_skills import local_links
ROOT = Path(__file__).resolve().parents[1]
class AgentWorkflowTests(unittest.TestCase):
    def test_all_skill_workflows(self):
        paths = list((ROOT / "skills").glob("*/SKILL.md"))
        self.assertEqual(len(paths), 18)
        for path in paths:
            text = path.read_text(encoding="utf-8")
            description = next(line for line in text.splitlines() if line.startswith("description: "))
            self.assertIn("Don't use", description)
            self.assertLessEqual(len(description), 1024)
            self.assertLessEqual(len(text.splitlines()), 150)
            for heading in ("Activation", "Inspect first", "Decision tree", "Workflow", "Mandatory rules", "Prohibited behaviors", "Conditional references", "Verification gates", "Completion criteria"):
                self.assertIn("## " + heading, text, str(path))
            self.assertTrue(list(local_links(text)))
    def test_index_regressions(self):
        front = (ROOT / "frontend/index.md").read_text()
        back = (ROOT / "backend/index.md").read_text()
        for old in ("token refresh queue", "Zustand WebSocket store", "proxy.ts auth gate", "ad-blocker proxy rewrites"):
            self.assertNotIn(old, front)
        for old in ("agent asks the user questions first", "setup.md` only", "{ detail, code, field_errors }"):
            self.assertNotIn(old, back)
