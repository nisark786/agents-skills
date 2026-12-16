"""Parse reference fragments without importing or executing their contents."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ExampleTests(unittest.TestCase):
    def test_backend_python_syntax_and_route_parameters(self):
        count = 0
        for path in (ROOT / "backend").glob("*.md"):
            text = path.read_text(encoding="utf-8")
            for block in re.finditer(r"^```python\n([\s\S]*?)^```", text, re.M):
                count += 1
                start = text.count("\n", 0, block.start()) + 2
                with self.subTest(path=path.name, start=start):
                    module = ast.parse(block[1], filename=f"{path.name} block at {start}")
                    if path.name != "routers-endpoints.md":
                        continue
                    for node in module.body:
                        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            continue
                        params = {a.arg for a in node.args.args + node.args.kwonlyargs}
                        for dec in node.decorator_list:
                            if not isinstance(dec, ast.Call) or not dec.args:
                                continue
                            first = dec.args[0]
                            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                                names = set(re.findall(r"\{(\w+)(?::\w+)?\}", first.value))
                                self.assertFalse(names - params, f"{node.name}: {names - params}")
        self.assertGreater(count, 0)

    def test_isolated_test_settings(self):
        text = (ROOT / "backend/testing-patterns.md").read_text()
        for unsafe in ("metadata.drop_all", ".flushdb(", 'replace("/mydb"', "create_access_token(str(user.id))"):
            self.assertNotIn(unsafe, text)
        for guard in ('os.environ["TEST_DATABASE_URL"]', 'join_transaction_mode="create_savepoint"',
                      "current_database()", "await outer.rollback()"):
            self.assertIn(guard, text)

    def test_ui_contract_has_one_owner(self):
        docs = {p.name: p.read_text() for p in (ROOT / "frontend").glob("*.md")}
        self.assertEqual([name for name, doc in docs.items() if "export type ActionResult<" in doc],
                         ["server-actions.md"])
        for doc in docs.values():
            for stale in ("All forms use React Hook Form", "Never use useState for form fields",
                          "Never use mutation onSuccess for cache invalidation",
                          "Never default export components"):
                self.assertNotIn(stale, doc)
