"""Strict original application LOC counter for NexusERP (excludes dependencies, generated artifacts, and build output)."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EXCLUDED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "node_modules",
        "dist",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".vite",
        "coverage",
        "playwright-report",
        "test-results",
        "storage",
        "alembic",
    }
)


@dataclass
class CategoryStats:
    files: int = 0
    raw_lines: int = 0
    code_lines: int = 0


def classify_file(rel: Path) -> str | None:
    parts = rel.parts
    if any(p in EXCLUDED_DIRS for p in parts):
        return None
    suffix = rel.suffix.lower()
    name = rel.name

    # Exclude lockfiles, tsbuildinfo, sqlite db files
    if name in {"package-lock.json", "tsconfig.tsbuildinfo"} or suffix in {".db", ".sqlite", ".sqlite3", ".pyc"}:
        return None

    if parts[0] == "backend" and len(parts) >= 2:
        if parts[1] == "tests" and suffix == ".py":
            return "tests_backend"
        if parts[1] == "app" and suffix == ".py":
            return "backend"
    if parts[0] == "frontend":
        if "tests" in parts or "e2e" in parts:
            if suffix in {".ts", ".tsx"}:
                return "tests_frontend"
        elif len(parts) >= 2 and parts[1] == "src" and suffix in {".ts", ".tsx", ".css"}:
            return "frontend"
    if parts[0] == "scripts" and suffix in {".py", ".ps1", ".sh"}:
        return "scripts"
    if parts[0] == "docs" and suffix == ".md":
        return "docs"
    if suffix in {".yml", ".yaml"} or name in {"Dockerfile", "docker-compose.yml", "docker-compose.dev.yml", "nginx.conf", "README.md"}:
        return "infra_docs"
    return None


def count_lines(path: Path) -> tuple[int, int]:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    raw = len(lines)
    suffix = path.suffix.lower()
    code = 0
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if suffix == ".py" and stripped.startswith("#"):
            continue
        if suffix in {".ts", ".tsx", ".css"} and (stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*")):
            continue
        code += 1
    return raw, code


def compute_loc() -> dict[str, dict[str, int]]:
    buckets: dict[str, CategoryStats] = {
        "backend": CategoryStats(),
        "frontend": CategoryStats(),
        "tests": CategoryStats(),
        "scripts": CategoryStats(),
        "docs": CategoryStats(),
        "infra_docs": CategoryStats(),
    }

    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        cat = classify_file(rel)
        if cat is None:
            continue
        raw, code = count_lines(path)
        target_key = "tests" if cat in {"tests_backend", "tests_frontend"} else cat
        buckets[target_key].files += 1
        buckets[target_key].raw_lines += raw
        buckets[target_key].code_lines += code

    summary: dict[str, dict[str, int]] = {}
    for k, v in buckets.items():
        summary[k] = {"files": v.files, "raw_lines": v.raw_lines, "code_lines": v.code_lines}

    app_and_tests_raw = sum(buckets[k].raw_lines for k in ("backend", "frontend", "tests", "scripts"))
    app_and_tests_code = sum(buckets[k].code_lines for k in ("backend", "frontend", "tests", "scripts"))
    total_all_raw = sum(v.raw_lines for v in buckets.values())
    total_all_code = sum(v.code_lines for v in buckets.values())
    summary["TOTAL_APPLICATION_CODE"] = {
        "files": sum(buckets[k].files for k in ("backend", "frontend", "tests", "scripts")),
        "raw_lines": app_and_tests_raw,
        "code_lines": app_and_tests_code,
    }
    summary["TOTAL_INCLUDING_DOCS_INFRA"] = {
        "files": sum(v.files for v in buckets.values()),
        "raw_lines": total_all_raw,
        "code_lines": total_all_code,
    }
    return summary


if __name__ == "__main__":
    report = compute_loc()
    if "--json" in sys.argv:
        print(json.dumps(report, indent=2))
    else:
        print("NexusERP Original Codebase LOC Report (excluding .venv, node_modules, dist, alembic, caches):")
        print("-" * 78)
        for cat, vals in report.items():
            print(f"{cat:<28} | files: {vals['files']:>4} | raw: {vals['raw_lines']:>7} | non-blank/comment: {vals['code_lines']:>7}")
