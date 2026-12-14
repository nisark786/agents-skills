import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class FullstackDocumentationTests(unittest.TestCase):
    def test_shared_error_contract(self):
        for name in ("api-integration", "error-handling"):
            text = (ROOT / "frontend" / (name + ".md")).read_text()
            self.assertIn("data?.error?.message", text)
            self.assertNotIn("data?.message ??", text)

    def test_removed_unprotected_examples(self):
        checks = {
            "backend/setup.md": ['@router.get("/", response_model=UserList)'],
            "backend/background-tasks.md": ['async def get_job_status(job_id: str)'],
            "frontend/payment-integration.md": ['stripe.prices.retrieve(priceId)'],
            "frontend/setup.md": ['baseURL: env.NEXT_PUBLIC_API_URL'],
        }
        for path, patterns in checks.items():
            content = (ROOT / path).read_text()
            for pattern in patterns:
                self.assertNotIn(pattern, content, path)
