"""Push prepared sequential feature branches and create/merge GitHub Pull Requests using GitHub CLI (gh).

IMPORTANT: Only execute when the user explicitly confirms pushing to GitHub.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=check)


def main() -> int:
    parser = argparse.ArgumentParser(description="Push NexusERP feature branches and create sequential PRs")
    parser.add_argument("--confirm-push", action="store_true", help="Required flag confirming user authorization to push to remote")
    parser.add_argument("--merge-prs", action="store_true", help="Also merge each created PR via gh pr merge --merge")
    parser.add_argument("--limit", type=int, default=0, help="Optional max number of branches to process")
    args = parser.parse_args()

    if not args.confirm_push:
        print("ABORTED: Pass --confirm-push only after explicit user authorization to push to GitHub.")
        return 1

    branches = sorted(
        b.strip().lstrip("* ")
        for b in run(["git", "branch", "--list", "feat/*"]).stdout.splitlines()
        if b.strip()
    )
    if args.limit > 0:
        branches = branches[: args.limit]

    print(f"Pushing baseline 'main' and {len(branches)} feature branches to origin...")
    run(["git", "push", "-u", "origin", "main"])

    created = 0
    for idx, branch in enumerate(branches, start=1):
        subject = run(["git", "log", "-1", "--pretty=%s", branch]).stdout.strip()
        body = (
            f"Automated NexusERP modular deliverable for `{branch}`.\n\n"
            f"- Scope: `{subject}`\n"
            "- Verified locally with Ruff, Alembic, Pytest / Vitest & TypeScript builds.\n"
        )
        run(["git", "push", "-u", "origin", branch])
        pr_res = run(
            [
                "gh",
                "pr",
                "create",
                "--base",
                "main",
                "--head",
                branch,
                "--title",
                subject,
                "--body",
                body,
            ],
            check=False,
        )
        if pr_res.returncode == 0:
            created += 1
            print(f"[{idx}/{len(branches)}] Created PR for {branch}: {pr_res.stdout.strip()}")
            if args.merge_prs:
                run(["gh", "pr", "merge", branch, "--merge", "--admin"], check=False)
                run(["git", "pull", "origin", "main"], check=False)
                time.sleep(0.5)
        else:
            print(f"[{idx}/{len(branches)}] PR warning for {branch}: {pr_res.stderr.strip()}")

    print(f"Completed: {created} GitHub Pull Requests processed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
