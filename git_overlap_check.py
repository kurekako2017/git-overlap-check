#!/usr/bin/env python3
"""Report local paths that overlap a proposed Git tree change."""
import argparse
import bisect
import json
import os
import subprocess
import sys


def git(repo, *args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True, env=env)
    if p.returncode:
        raise RuntimeError(os.fsdecode(p.stderr).strip() or "Git command failed")
    return p.stdout


def paths(repo, *args):
    return {p.rstrip(b"/") for p in git(repo, *args).split(b"\0") if p}


def overlaps(path, targets, ordered):
    if path in targets:
        return True
    parts = path.split(b"/")
    if any(b"/".join(parts[:i]) in targets for i in range(1, len(parts))):
        return True
    prefix = path + b"/"
    pos = bisect.bisect_left(ordered, prefix)
    return pos < len(ordered) and ordered[pos].startswith(prefix)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", help="existing local ref or commit, e.g. origin/main")
    parser.add_argument("-C", "--repo", default=".", help="path within a worktree")
    parser.add_argument("--json", action="store_true", help="emit a JSON summary")
    args = parser.parse_args()
    try:
        root = os.fsdecode(git(args.repo, "rev-parse", "--show-toplevel").removesuffix(b"\n"))
        head = git(root, "rev-parse", "--verify", "HEAD^{commit}").strip().decode("ascii")
        target = git(root, "rev-parse", "--verify", "--end-of-options",
                     args.target + "^{commit}").strip().decode("ascii")
        changed = paths(root, "diff", "--name-only", "--no-renames", "-z", head, target, "--")
        conflicts = paths(root, "diff", "--name-only", "--diff-filter=U", "-z", "--")
        working = paths(root, "diff", "--name-only", "--no-renames", "-z", "--")
        staged = paths(root, "diff", "--cached", "--name-only", "--no-renames", "-z", "--")
        untracked = paths(root, "ls-files", "--others", "--exclude-standard", "-z", "--")
        ignored = (paths(root, "ls-files", "--others", "--ignored", "--exclude-standard",
                         "--directory", "-z", "--") if changed else set())
        ordered = sorted(changed)
        hits = []
        for path in sorted(working | staged | untracked | ignored | conflicts):
            if path not in conflicts and not overlaps(path, changed, ordered):
                continue
            kinds = [kind for kind, entries in (
                ("unstaged", working), ("staged", staged), ("untracked", untracked),
                ("ignored", ignored), ("unmerged", conflicts)
            ) if path in entries]
            hits.append({"path": os.fsdecode(path), "kinds": kinds})
    except (OSError, RuntimeError) as exc:
        print(f"git-overlap-check: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"head": head, "target": target,
                          "changed_paths": len(changed), "overlaps": hits}))
    else:
        for hit in hits:
            print(f"{','.join(hit['kinds'])}: {json.dumps(hit['path'], ensure_ascii=True)}")
        print(f"{len(hits)} local conflict(s); {len(changed)} incoming path(s).")
    return int(bool(hits))


if __name__ == "__main__":
    sys.exit(main())
