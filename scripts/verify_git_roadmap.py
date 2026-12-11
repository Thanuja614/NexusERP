"""Verify Git commit/branch ancestry and sequential PR readiness for all 200+ feature branches."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_git(args: list[str], cwd: Path = ROOT) -> str:
    res = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def verify_roadmap(clone_dir: Path | None = None) -> dict[str, object]:
    main_sha = run_git(["rev-parse", "main"])
    dev_sha = run_git(["rev-parse", "develop"])
    total_commits = int(run_git(["rev-list", "--count", "develop"]))
    ahead_of_main = int(run_git(["rev-list", "--count", "main..develop"]))
    branches = sorted(
        b.strip().lstrip("* ")
        for b in run_git(["branch", "--list", "feat/*"]).splitlines()
        if b.strip()
    )

    shas = run_git(["rev-list", "--reverse", "main..develop"]).splitlines()
    empty_commits: list[str] = []
    linear_chain_verified = True
    prev_sha = main_sha
    for sha in shas:
        parents = run_git(["show", "-s", "--format=%P", sha]).split()
        if parents != [prev_sha]:
            linear_chain_verified = False
        prev_sha = sha
        stat = run_git(["show", "--stat", "--format=", sha])
        if not stat.strip():
            empty_commits.append(sha)

    branch_shas = {run_git(["rev-parse", br]): br for br in branches}
    branches_on_chain = sum(1 for sha in shas if sha in branch_shas)

    merged_count = 0
    if clone_dir is not None and branches:
        if clone_dir.exists():
            shutil.rmtree(clone_dir, ignore_errors=True)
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
                raise RuntimeError(f"Merge conflict on branch {br}: {res.stderr}")
            merged_count += 1
        shutil.rmtree(clone_dir, ignore_errors=True)

    return {
        "main_sha": main_sha[:10],
        "develop_sha": dev_sha[:10],
        "total_develop_commits": total_commits,
        "commits_ahead_of_main": ahead_of_main,
        "feature_branch_count": len(branches),
        "branches_verified_on_chain": branches_on_chain,
        "strict_linear_ancestry": linear_chain_verified,
        "empty_commits": empty_commits,
        "clone_merge_count": merged_count,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify local PR branch sequence on NexusERP")
    parser.add_argument("--clone-dir", type=Path, default=None, help="Optional scratch directory to simulate sequential --no-ff merges")
    args = parser.parse_args()

    result = verify_roadmap(clone_dir=args.clone_dir)
    for k, v in result.items():
        print(f"{k}: {v}")
    if result["empty_commits"] or not result["strict_linear_ancestry"]:
        return 1
    if int(result["feature_branch_count"]) < 200:
        print("WARNING: Feature branch count is below 200.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
