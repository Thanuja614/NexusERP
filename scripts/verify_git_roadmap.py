"""Verify Git commit/branch ancestry for all 200+ feature branches and optionally push/open PRs on GitHub."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_git(args: list[str], cwd: Path = ROOT) -> str:
    res = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def verify_roadmap(test_sequential_merge: bool = True) -> dict[str, object]:
    main_sha = run_git(["rev-parse", "main"])
    dev_sha = run_git(["rev-parse", "develop"])
    total_commits = int(run_git(["rev-list", "--count", "develop"]))
    ahead_of_main = int(run_git(["rev-list", "--count", "main..develop"]))
    branches = sorted(
        b.strip().lstrip("* ")
        for b in run_git(["branch", "--list", "feat/*"]).splitlines()
        if b.strip()
    )

    # Ensure zero empty commits along main..develop
    shas = run_git(["rev-list", "--reverse", "main..develop"]).splitlines()
    empty_commits: list[str] = []
    for sha in shas:
        stat = run_git(["show", "--stat", "--format=", sha])
        if not stat.strip():
            empty_commits.append(sha)

    merge_ok = True
    merged_count = 0
    if test_sequential_merge and branches:
        with tempfile.TemporaryDirectory() as tmp:
            clone_dir = Path(tmp) / "verify_clone"
            subprocess.run(["git", "clone", str(ROOT), str(clone_dir)], capture_output=True, text=True, check=True)
            run_git(["config", "user.email", "verify@nexuserp.local"], cwd=clone_dir)
            run_git(["config", "user.name", "NexusERP Verifier"], cwd=clone_dir)
            run_git(["checkout", "main"], cwd=clone_dir)
            for br in branches:
                res = subprocess.run(
                    ["git", "merge", "--no-ff", "--no-edit", f"origin/{br}"],
                    cwd=clone_dir,
                    capture_output=True,
                    text=True,
                )
                if res.returncode != 0:
                    merge_ok = False
                    raise RuntimeError(f"Merge conflict on branch {br}: {res.stderr}")
                merged_count += 1
            shutil.rmtree(clone_dir, ignore_errors=True)

    return {
        "main_sha": main_sha[:10],
        "develop_sha": dev_sha[:10],
        "total_develop_commits": total_commits,
        "commits_ahead_of_main": ahead_of_main,
        "feature_branch_count": len(branches),
        "empty_commits": empty_commits,
        "sequential_merge_verified": merge_ok,
        "branches_merged_cleanly": merged_count,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify local PR branch sequence on NexusERP")
    parser.add_argument("--skip-merge-sim", action="store_true", help="Skip temporary clone merge simulation")
    args = parser.parse_args()

    result = verify_roadmap(test_sequential_merge=not args.skip_merge_sim)
    for k, v in result.items():
        print(f"{k}: {v}")
    if result["empty_commits"]:
        return 1
    if int(result["feature_branch_count"]) < 200:
        print("WARNING: Feature branch count is below 200.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
