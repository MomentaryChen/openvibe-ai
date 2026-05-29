---
name: git-worktree-dev
description: >-
  Creates and manages git worktrees for any repository so feature work runs on a
  new branch in a separate folder without disturbing the current checkout. Covers
  branch naming, worktree add/list/remove, dependency bootstrap, push/PR handoff,
  and cleanup. Use when the user asks for worktree, isolated branch development,
  parallel branches, or 用 worktree 開新分支開發.
disable-model-invocation: true
---

# Git worktree development (generic)

Use **git worktree** so the user keeps their current checkout (often `develop`) while implementing a feature in a **new branch + separate folder**.

## Repo conventions

| Item | Default |
|------|---------|
| Integration branch | Auto-detect from repo (prefer `develop`, else default branch) |
| Release branch | Usually `main` / default branch |
| Remote | `origin` (resolve from current repo) |
| Main checkout | Resolve with `git rev-parse --show-toplevel` |
| Worktree root | `<repo parent>/worktree` unless user specifies another path |

## Safety (always)

- **Never** change git config.
- **Never** `git push --force` to protected branches (for example `main`/`master`/`develop`) unless the user explicitly requests it.
- **Never** skip hooks (`--no-verify`) unless the user asks.
- Before `worktree add`, confirm the target path does **not** exist and is not already listed in `git worktree list`.
- Run destructive git commands (`worktree remove`, `branch -D`) only after the user confirms or the task is clearly finished.

## When to use a worktree

Use a worktree when the user wants to:

- Start a feature without stashing or switching away from the current branch.
- Run two branches side by side (e.g. `develop` in main folder, `feat/...` in another).
- Avoid `node_modules` / build churn from repeated `git checkout`.

Stay in the **existing checkout** only if the user explicitly wants a simple `git switch -c` in the same folder.

## Workflow

Copy and track progress:

```
Worktree task:
- [ ] 1. Confirm branch name + base branch
- [ ] 2. Choose worktree path
- [ ] 3. git fetch + worktree add -b
- [ ] 4. Install deps in worktree (pnpm install)
- [ ] 5. Implement / test in worktree path only
- [ ] 6. Commit, push branch, PR (if requested)
- [ ] 7. Remove worktree when done (optional)
```

### Step 1 — Branch name

- Prefer: `feat/<short-topic>`, `fix/<short-topic>`, `chore/<short-topic>`.
- If the user only describes the task, propose a branch name and confirm once.
- Base branch: infer by priority:
  1. user-specified branch
  2. existing local `develop`
  3. `origin/HEAD` target (default branch)
  4. fallback `main`

### Step 2 — Worktree path

Use a predictable path under a shared worktree root:

```text
<repo-parent>/worktree/<repo-name>--<slug>
```

Example: branch `feat/terminal-search` →  
`D:/projects/worktree/my-repo--feat-terminal-search`

**Slug rules:** take branch name, replace `/` and `\` with `-`, remove characters unsafe in paths, lowercase optional.

Before first `worktree add`, ensure the root exists:

```powershell
New-Item -ItemType Directory -Force -Path "<repo-parent>/worktree"
```

Override only if the user names a different base path.

### Step 3 — Create worktree

From the **main** repository root (not inside an existing worktree unless adding another linked tree):

```powershell
git fetch origin
git worktree list
```

Create branch and directory in one step:

```powershell
New-Item -ItemType Directory -Force -Path "<repo-parent>/worktree"
git worktree add -b feat/terminal-search "<repo-parent>/worktree/<repo-name>--feat-terminal-search" <base-branch>
```

If the branch already exists locally:

```powershell
git worktree add "<repo-parent>/worktree/<repo-name>--feat-terminal-search" feat/terminal-search
```

If the branch exists only on remote:

```powershell
git fetch origin feat/terminal-search:feat/terminal-search
git worktree add "<repo-parent>/worktree/<repo-name>--feat-terminal-search" feat/terminal-search
```

**All file edits, terminal commands, and tests for this task** should run with cwd = the **worktree path**, not the original checkout (unless the user says otherwise).

Tell the user explicitly:

- Worktree path
- Branch name
- Base branch used

### Step 4 — Bootstrap the worktree

In the worktree directory:

```powershell
cd "<repo-parent>/worktree/<repo-name>--feat-terminal-search"
<install-command>
```

Install command detection:

- `pnpm-lock.yaml` → `pnpm install`
- `yarn.lock` → `yarn install`
- `package-lock.json` → `npm install`
- Python project with `pyproject.toml` / `requirements*.txt` → use project-standard installer (`uv`, `poetry`, `pip`, etc.)

Optional before first PR / when touching build-sensitive code:

```powershell
<build-command>
<lint-command>
```

### Step 5 — Develop

- Commit on the worktree branch only.
- Do not commit unrelated changes in the original checkout.
- If the user needs updates from base branch:

```powershell
git fetch origin
git merge origin/<base-branch>
# or: git rebase origin/<base-branch>  (only if user prefers rebase)
```

### Step 6 — Push and PR

```powershell
git push -u origin HEAD
```

Create PR with `gh` when the user asks (base = chosen `<base-branch>` unless user specifies otherwise):

```powershell
gh pr create --base <base-branch> --title "..." --body "..."
```

Before `gh pr create`, run `git status`, `git diff`, and `git log` per the repository’s PR workflow rules.

### Step 7 — Cleanup (after merge or abandon)

When the user is done with the worktree:

```powershell
cd "<repo-root>"
git worktree remove "<repo-parent>/worktree/<repo-name>--feat-terminal-search"
```

If Git refuses because of uncommitted changes, stop and ask — do not use `--force` unless the user explicitly wants to discard that worktree’s uncommitted files.

Optional branch cleanup after merge:

```powershell
git branch -d feat/terminal-search
git fetch origin --prune
```

## Quick reference

| Action | Command |
|--------|---------|
| List worktrees | `git worktree list` |
| Add new branch + dir | `git worktree add -b <branch> <path> <base>` |
| Add existing branch | `git worktree add <path> <branch>` |
| Remove worktree | `git worktree remove <path>` |
| Prune stale metadata | `git worktree prune` |

## Failure handling

| Problem | Action |
|---------|--------|
| Path already exists | Pick a new slug or ask user to remove/rename the folder |
| Branch already checked out | `git worktree list` — one branch cannot be checked out in two places |
| Dependency install fails | Fix in worktree using repo's package manager; see [reference.md](reference.md) |
| User continues in wrong folder | Remind them of worktree path; `git branch --show-current` in each dir |

## Additional resources

- Troubleshooting and multi-worktree notes: [reference.md](reference.md)
