"""Typecheck the shipped form/action snippets. No application code is executed."""
from pathlib import Path
import json
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "examples/postgres-stack/web"
# Explicit filenames prevent a Markdown heading from controlling file writes.
FILES = {
    "src/lib/action-result.ts",
    "components/ProfileBoundary.tsx",
    "app/api/ready/route.ts",
    "features/products/actions/createProduct.ts",
    "features/products/components/CreateProductForm.tsx",
    "components/ui/SubmitButton.tsx",
    "features/users/actions/uploadAvatar.ts",
    "features/users/components/AvatarForm.tsx",
    "features/products/actions/openProduct.ts",
}
PORTS = """
declare module '@/lib/auth' {
  export interface Session { user: { id: string } }
  export function requireServerSession(): Promise<Session>
}
declare module '@/lib/server-api' {
  import type { Session } from '@/lib/auth'
  type Result<T> = {ok: true, data: T} | {ok: false, reason: 'rejected' | 'unknown'}
  export function apiFor(session: Session): {
    createProduct(body: {name: string, price: number}): Promise<Result<{id: string}>>
    replaceMyAvatar(file: File): Promise<Result<{url: string}>>
  }
}
"""


def check():
    text = (ROOT / "frontend/server-actions.md").read_text(encoding="utf-8")
    blocks = re.findall(r"^```tsx?\n([\s\S]*?)^```", text, re.M)
    for filename, label in (("error-handling.md", "components/ProfileBoundary.tsx"),
                            ("analytics-monitoring.md", "app/api/ready/route.ts")):
        other = (ROOT / "frontend" / filename).read_text(encoding="utf-8")
        blocks.extend(block for block in re.findall(r"^```tsx?\n([\s\S]*?)^```", other, re.M)
                      if block.startswith("// " + label + "\n"))
    selected = set()
    with tempfile.TemporaryDirectory(dir=WEB) as tmp:
        out = Path(tmp)
        for block in blocks:
            first = block.splitlines()[0].removeprefix("// ")
            if first in FILES:
                selected.add(first)
                target = out / first.removeprefix("src/")
            elif "export function TodoList(" in block:
                target = out / "TodoList.tsx"
            else:
                raise ValueError(f"Unmapped action example: {first}")
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                raise ValueError(f"Duplicate action example {first}")
            target.write_text(block, encoding="utf-8")
        if selected != FILES or not (out / "TodoList.tsx").exists():
            raise ValueError(f"Missing action example. Check TodoList and {FILES - selected}")
        (out / "ports.d.ts").write_text(PORTS, encoding="utf-8")
        (out / "tsconfig.json").write_text(json.dumps({
            "compilerOptions": {
                "strict": True, "noEmit": True, "skipLibCheck": True,
                "module": "esnext", "moduleResolution": "bundler",
                "jsx": "react-jsx", "target": "es2022",
                "noUnusedLocals": True, "paths": {"@/*": ["./*"]}
            }
        }), encoding="utf-8")
        subprocess.run(["node", "node_modules/typescript/bin/tsc", "-p", str(out)],
                       cwd=WEB, check=True)
    print(f"Strict typecheck passed for {len(blocks)} Next.js examples")


if __name__ == "__main__":
    check()
