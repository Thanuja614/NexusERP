"""Generate Markdown REST API endpoint documentation directly from FastAPI OpenAPI schema."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.main import create_app  # noqa: E402


def build_api_markdown() -> str:
    schema = create_app().openapi()
    paths: dict[str, dict] = schema.get("paths", {})
    by_tag: dict[str, list[tuple[str, str, str]]] = defaultdict(list)

    for path, methods in sorted(paths.items()):
        for method, meta in methods.items():
            if method.lower() not in {"get", "post", "put", "patch", "delete"}:
                continue
            tags = meta.get("tags") or ["General"]
            summary = (meta.get("summary") or meta.get("operationId") or "").replace("|", "/")
            by_tag[tags[0]].append((method.upper(), path, summary))

    lines = [
        "# NexusERP REST API Reference",
        "",
        f"Auto-generated from OpenAPI `{schema.get('openapi', '3.1.0')}` specification: **{len(paths)} endpoint paths**, **{sum(len(v) for v in by_tag.values())} operations**, **{len(schema.get('components', {}).get('schemas', {}))} schemas**.",
        "",
        "Interactive Swagger UI: `/docs` | ReDoc: `/redoc` | Raw OpenAPI JSON: `/openapi.json`",
        "",
    ]
    for tag in sorted(by_tag):
        lines.append(f"## {tag}")
        lines.append("")
        lines.append("| Method | Endpoint | Operation |")
        lines.append("| :--- | :--- | :--- |")
        for method, path, summary in by_tag[tag]:
            lines.append(f"| `{method}` | `{path}` | {summary} |")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    out_file = ROOT / "docs" / "API_REFERENCE.md"
    content = build_api_markdown()
    out_file.write_text(content, encoding="utf-8")
    print(f"Generated {out_file} ({len(content.splitlines())} lines).")
