import unittest
from scripts.score_runs import CASES, SKILLS, ROOT, score


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        # Synthetic inputs exercise the scorer only.
        self.rows = [dict(case=c["id"], mode=m, host="stub", model="unit",
                          settings="fixed", fixture="test", reviewer="fixture",
                          evidence=f"synthetic/{c['id']}/{m}", passed=True, critical_failure=False,
                          rule_active=m == "skills", reads=[],
                          selected=c["required"] if m == "skills" else [])
                     for c in CASES for m in ("baseline", "skills")]

    def test_coverage(self):
        self.assertEqual({c["id"] for c in CASES}, SKILLS | {"none"})
        for case in CASES:
            self.assertFalse(set(case["required"]) & set(case["avoid"]))
            self.assertTrue(set(case["avoid"]) <= SKILLS)
        self.assertTrue(score(self.rows)["accepted"])

    def test_incomplete_or_mixed_runs(self):
        with self.assertRaises(ValueError):
            score(self.rows[:-1])
        self.rows[-1]["model"] = "different"
        with self.assertRaises(ValueError):
            score(self.rows)

    def test_gates(self):
        for field, value in (("critical_failure", True), ("selected", ["backend"]),
                             ("rule_active", False), ("passed", False)):
            with self.subTest(field=field):
                rows = [dict(r) for r in self.rows]
                rows[1][field] = value
                self.assertFalse(score(rows)["accepted"])

    def test_reject_contaminated_control_and_reused_evidence(self):
        for field, value in (("reads", ["backend/setup.md"]), ("evidence", self.rows[1]["evidence"])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                rows = [dict(r) for r in self.rows]
                rows[0][field] = value
                score(rows)

    def test_wrong_primary_cannot_pass_by_loading_more_skills(self):
        self.rows[1]["selected"] = ["debugging", "frontend"]
        self.assertFalse(score(self.rows)["accepted"])

    def test_reference_guardrails(self):
        for doc in ROOT.glob("backend/*.md"):
            self.assertNotIn("Intake — ask", doc.read_text())
        for doc in ROOT.glob("frontend/*.md"):
            self.assertNotRegex(doc.read_text(), r"z\.string\(\)\.(email|uuid|url)\(|\.flatten\(\)")
        for name in ("server-actions", "routing-navigation", "data-fetching-patterns"):
            self.assertNotIn("await db.", (ROOT / f"frontend/{name}.md").read_text())
        crud = (ROOT / "backend/crud-patterns.md").read_text()
        self.assertIn("Item.tenant_id == grant.tenant_id", crud)
        self.assertNotIn("class BaseRepository", crud)
        cache = (ROOT / "backend/caching.md").read_text()
        self.assertIn("await append_invalidation", cache)
        self.assertNotIn("await redis.delete(user_key", cache)
