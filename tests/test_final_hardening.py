import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class FinalHardeningTests(unittest.TestCase):
    def test_tenant_boundary(self):
        content = (ROOT / "backend/dependency-injection.md").read_text()
        self.assertNotIn("return x_tenant_id", content)
        self.assertIn("active membership", content)
    def test_http_handler(self):
        content = (ROOT / "backend/error-handling.md").read_text()
        self.assertIn("app.add_exception_handler(StarletteHTTPException, http_exception_handler)", content)
    def test_parser_contract(self):
        for name in ("api-integration", "error-handling"):
            content = (ROOT / "frontend" / (name + ".md")).read_text()
            for marker in ("axios.isCancel(error)", "data?.request_id", 'headers["retry-after"]', 'headers["www-authenticate"]'):
                self.assertIn(marker, content)
