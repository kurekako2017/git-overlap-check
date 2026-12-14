# Git Overlap Check

A small, read-only Git preflight for developers who keep unfinished work in a
checkout while preparing to switch to another revision. It reports local work
that overlaps the paths that would change between HEAD and a target commit.

This is a standalone adaptation of a check used in internal release workflows
to spot local-path conflicts before synchronizing a checkout.

## Quick start

Requires Git 2.30+ and Python 3.9+. No Python packages are needed.

```sh
python3 git_overlap_check.py -C /path/to/my-checkout origin/main
python3 git_overlap_check.py -C /path/to/my-checkout --json feature/example
```

Pass a ref already available locally. The tool never fetches, switches, merges,
pushes, or intentionally writes to the checkout. It compares staged, unstaged,
untracked and ignored paths, including file/directory name collisions, and
reports any unmerged index paths. An ignored directory may be reported as a
whole, so treat those hits as prompts to inspect the directory.

Exit codes: **0** no overlap found; **1** overlap or unmerged path found;
**2** invalid input or a Git error. Output includes local path names. Review it
before sharing. This is a path check, not a merge simulator, and it does not
traverse submodule worktrees or resolve filesystem case and Unicode aliases.
Git's own checkout checks remain authoritative.

Run the focused tests with `python3 -m unittest discover -s tests -v`.
