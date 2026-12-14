"""Narrow regression guardrails, not semantic or application security tests."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class DocumentationRegressions(unittest.TestCase):
    def test_known_unsafe_examples_removed(self):
        forbidden = {
            "backend/websockets.md": ['query_params.get("token")', 'db: AsyncSession = Depends(get_db)', 'Token passed as query parameter'],
            "frontend/file-storage.md": ['NEXT_PUBLIC_S3_BUCKET', "access: 'public'", 'resolve(fileUrl)'],
            "frontend/realtime-patterns.md": ['setTimeout(() => get().connect(roomId)', "from 'next/offline'"],
            "backend/background-tasks.md": ['enqueue_job("send_email", to=user.email'],
            "backend/crud-patterns.md": ['async def get_or_create('],
            "backend/setup.md": ['user = await repo.get_by_id(user_id)\n    if not user or not user.is_active'],
            "frontend/setup.md": ['typescript@^7.0.0', 'useTypeScriptCli: true'],
            "frontend/server-actions.md": ['addOptimistic(id)'],
        }
        for path, patterns in forbidden.items():
            content = (ROOT / path).read_text(encoding="utf-8")
            for pattern in patterns:
                with self.subTest(path=path, pattern=pattern):
                    self.assertNotIn(pattern, content)

    def test_key_contracts_present(self):
        required = {
            "backend/dependency-injection.md": ["require_principal", "revocation", "authorization version"],
            "backend/background-tasks.md": ["outbox row", "same unit of work"],
            "frontend/file-storage.md": ["opaque intent ID", "verified file ID"],
            "frontend/realtime-patterns.md": ["clearTimeout(timer)", "socket !== ws", "stopped = true"],
            "frontend/server-actions.md": ["startTransition(async () =>", "setOptimistic("],
            "backend/websockets.md": ["exact Origin", "short database"],
        }
        for path, patterns in required.items():
            content = (ROOT / path).read_text(encoding="utf-8")
            for pattern in patterns:
                with self.subTest(path=path, pattern=pattern):
                    self.assertIn(pattern, content)
