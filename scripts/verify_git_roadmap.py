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

    # Single fast git call yielding commit SHA, parents, and changed-file summary
    log_raw = run_git(["log", "--reverse", "--format=__COMMIT__%H|%P", "--shortstat", "main..develop"])
    shas: list[str] = []
    empty_commits: list[str] = []
    linear_chain_verified = True
    prev_sha = main_sha

    blocks = [b for b in log_raw.split("__COMMIT__") if b.strip()]
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        header = lines[0]
        sha, _, parents_raw = header.partition("|")
        parents = parents_raw.split()
        shas.append(sha)
        if parents != [prev_sha]:
            linear_chain_verified = False
        prev_sha = sha
        has_stat = any("file" in ln and "changed" in ln for ln in lines[1:])
        if not has_stat:
            empty_commits.append(sha)

    refs_raw = run_git(["for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads/feat/"])
    branches: list[str] = []
    branch_shas: dict[str, str] = {}
    for line in refs_raw.splitlines():
        if not line.strip():
            continue
        sha, _, br = line.partition(" ")
        branches.append(br)
        branch_shas[sha] = br
    branches.sort()

    total_commits = int(run_git(["rev-list", "--count", "develop"]))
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
        "commits_ahead_of_main": len(shas),
        "feature_branch_count": len(branches),
        "branches_verified_on_chain": branches_on_chain,
        "strict_linear_ancestry": linear_chain_verified,
        "empty_commits": empty_commits,
        "clone_merge_count": merged_count,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify local PR branch sequence on NexusERP")
    parser.add_argument(
        "--clone-dir", type=Path, default=None, help="Optional scratch directory to simulate sequential --no-ff merges"
    )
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
