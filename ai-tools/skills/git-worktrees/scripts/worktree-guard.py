"""Create or check a linked worktree from its main checkout."""

import argparse
import os
import re
import subprocess
from pathlib import Path


def git(repo, *args, data=None, test=False, strict=False):
    result = subprocess.run(
        ["git", "--no-replace-objects", "--no-optional-locks", *args],
        cwd=repo,
        input=data,
        capture_output=True,
        check=False,
    )
    if result.returncode not in ((0, 1) if test else (0,)) or (
        strict and result.stderr
    ):
        reason = os.fsdecode(result.stderr).strip() or f"git {args[0]} failed"
        raise ValueError(reason)
    if test:
        return result.returncode == 0
    return os.fsdecode(result.stdout).removesuffix("\n")


def physical(path):
    if not path.is_absolute() or ".." in path.parts or path.resolve() != path:
        raise ValueError(f"expected an absolute path without redirection: {path}")
    return path


def common_dir(path):
    return Path(
        git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
    ).resolve(strict=True)


def ignored(repo, path):
    return git(repo, "check-ignore", "-q", "--", f"{path}/", test=True)


def cache_parent(repo):
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    name = re.sub(r"[^a-zA-Z0-9._-]+", "-", repo.name)[:80]
    digest = git(repo, "hash-object", "--stdin", data=os.fsencode(repo))
    parent = cache / "git-worktrees" / f"{name}-{digest}"
    if parent.is_relative_to(repo) and not ignored(repo, parent):
        raise ValueError("repository-local cache directory must be ignored")
    return parent


def location(repo, preference):
    if preference:
        parent = physical(repo / preference)
        if parent.is_relative_to(repo) and not ignored(repo, parent):
            raise ValueError(
                "the preferred repository-local location must already be ignored"
            )
        return parent
    if ignored(repo, repo / ".worktrees"):
        return repo / ".worktrees"
    legacy = repo / "worktrees"
    if legacy.is_dir() and ignored(repo, legacy):
        return legacy
    return cache_parent(repo)


def verify(repo, path, branch, head):
    physical(path)
    if not (path / ".git").is_file() or (path / ".git").is_symlink():
        raise ValueError("expected a linked checkout with a regular .git file")
    if common_dir(path) != common_dir(repo) or git(
        path, "rev-parse", "--show-toplevel"
    ) != str(path):
        raise ValueError("wrong repository or checkout")
    ref = f"refs/heads/{branch}"
    if (
        git(path, "symbolic-ref", "HEAD") != ref
        or git(path, "rev-parse", "HEAD") != head
    ):
        raise ValueError("branch or commit differs from the reviewed checkout")
    # Git quotes pathnames in line mode. Keep exact NUL-delimited records instead.
    records = git(repo, "worktree", "list", "--porcelain", "-z").split("\0\0")
    expected = [f"worktree {path}", f"HEAD {head}", f"branch {ref}"]
    if not any(record.split("\0") == expected for record in records):
        raise ValueError("expected an exact, unlocked worktree registration")


def create(repo, args):
    branch = args.branch
    path = physical(location(repo, args.location) / branch)
    if path.exists() or path.is_symlink():
        raise ValueError(f"destination already exists: {path}")
    head = git(
        repo, "rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}"
    )
    for rev in args.expect:
        commit = git(
            repo, "rev-parse", "--verify", "--end-of-options", f"{rev}^{{commit}}"
        )
        if not git(repo, "merge-base", "--is-ancestor", commit, head, test=True):
            raise ValueError(f"expected local commit {commit} missing from {head}")
    git(repo, "worktree", "add", "-b", branch, "--", path, head)
    verify(repo, path, branch, head)
    print(f"WORKTREE_PATH={path}\nBRANCH={branch}\nHEAD={head}")


def clean(path):
    # Index flags can hide tracked edits, and plain worktree removal drops ignored files.
    entries = git(path, "ls-files", "-v", "-z", strict=True).split("\0")
    if any(item[:1].islower() or item.startswith("S ") for item in entries):
        raise ValueError("cannot verify assume-unchanged or skip-worktree files")
    changes = git(
        path,
        "-c",
        "core.fsmonitor=false",
        "-c",
        "core.untrackedCache=false",
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=all",
        "--ignored=matching",
        "--ignore-submodules=none",
        strict=True,
    )
    if changes:
        raise ValueError("preserve worktree with tracked, untracked or ignored changes")


def cleanup(repo, args):
    path = physical(args.path)
    local = (repo / ".worktrees", repo / "worktrees")
    managed = any(
        path == parent / args.branch and ignored(repo, parent) for parent in local
    )
    if not managed and path != cache_parent(repo) / args.branch:
        raise ValueError(
            "expected an exact managed path for this repository and branch"
        )
    verify(repo, path, args.branch, args.head)
    if args.remove_after == "merge":
        if (
            not args.base
            or git(repo, "symbolic-ref", "HEAD") != f"refs/heads/{args.base}"
        ):
            raise ValueError("specify the checked-out merge target with --base")
        if not git(repo, "merge-base", "--is-ancestor", args.head, "HEAD", test=True):
            raise ValueError("reviewed commit is not merged into the base")
    clean(path)
    if not args.remove_after:
        print(f"Checked and preserved {path} ({args.branch} at {args.head})")
        return
    git(repo, "worktree", "remove", "--", path)
    print(f"Removed {path} and kept branch {args.branch}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(required=True)
    add = commands.add_parser("create", allow_abbrev=False)
    add.set_defaults(action=create)
    add.add_argument("branch")
    add.add_argument("--location", type=Path)
    add.add_argument("--base", default="HEAD")
    add.add_argument("--expect", action="append", default=[], metavar="COMMIT")
    check = commands.add_parser("cleanup", allow_abbrev=False)
    check.set_defaults(action=cleanup)
    check.add_argument("branch")
    check.add_argument("path", type=Path)
    check.add_argument("--head", required=True, help="reviewed full commit ID")
    check.add_argument(
        "--remove-after", choices=("merge", "discard"), help="default: check only"
    )
    check.add_argument("--base", help="required for merge")
    args = parser.parse_args()
    repo = Path.cwd()
    try:
        if any(
            k in os.environ
            for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")
        ):
            raise ValueError("unset Git checkout and index overrides")
        if (
            git(repo, "rev-parse", "--show-toplevel") != str(repo)
            or Path(git(repo, "rev-parse", "--absolute-git-dir")).resolve()
            != common_dir(repo)
            or git(repo, "rev-parse", "--show-superproject-working-tree")
        ):
            raise ValueError("run from the main checkout root")
        if git(repo, "check-ref-format", "--branch", args.branch) != args.branch:
            raise ValueError("use a literal branch name")
        args.action(repo, args)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"Worktree guard stopped: {exc}\n")


if __name__ == "__main__":
    main()
