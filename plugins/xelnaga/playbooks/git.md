# Playbook: git — branch, new files, commits

How the team names the task branch, keeps new files tracked, and turns the finished work into commits. Raynor reads all of it (branch at gate 1, commits at gate 2). Tychus reads **Track new files** only: Tychus stages, but never commits, pushes, or switches branches. Opening the PR is in `pr.md`.

## Branch name

The pattern comes from `git.branch_pattern` in the config (`config.md`). Default:

```text
<type>/<key>-<short-description>
```

| Part | Rule |
|------|------|
| `<type>` | `feat` (new behavior), `fix` (bug fix), `chore` (maintenance, dependencies, config), `docs`, `refactor` (same behavior, new structure), `test` (tests only). |
| `<key>` | From the ticket key (`tracker.md`). Jira: the key as Jira shows it, `PROJ-123`. GitHub Issues: `gh-42`. |
| `<short-description>` | 2–5 words, kebab case, lower case, specific: `fix-csv-export-timeout`, not `fix` or `update`. |

**Pasted text with no key:** leave out the key and its dash: `<type>/<short-description>`, for example `fix/csv-export-timeout`. Never put `NO-TICKET-…` in a branch name.

Examples: `feat/PROJ-123-bulk-order-export`, `fix/gh-42-checkout-total-rounding`, `chore/upgrade-test-runner`.

When the repository's `CONTRIBUTING.md` (or the config pattern) names another format, follow it.

**Confirm (Raynor, gate 1).** Propose the name with the gate 1 batch (`gates.md`) and give one or two alternatives (another type, a shorter description) and "use the existing branch" when one exists for the ticket (`git branch --list '*<key>*'`, `git ls-remote --heads origin '*<key>*'`). Ask even when the user already typed a name, unless they said to use it as is.

**Create (Raynor, after gate 1).** In each repository the plan changes:

```bash
git fetch origin <base_branch>
git switch -c <branch> origin/<base_branch>   # new branch
git switch <branch>                           # existing branch
```

`<base_branch>` is `git.base_branch` (default: the repository's default branch). Use the same branch name in every repository. Members never create or switch branches.

## Track new files

Whoever creates a file for the task stages it, so nothing the task needs stays untracked (`??`).

1. After the work, run `git status --short` and list the `??` paths.
2. Stage each task file by name: `git add <path> ...`. Never `git add -A` or `git add .`.
3. Do **not** stage: secrets and local-only files (`.env` and its variants except `.env.example`, keys, credentials, local dumps, logs), the team workspace (`<workspace>/`), IDE folders, and files that do not belong to the task. Leave them untracked.
4. Run `git status --short` again. In the report, list what was staged and each file left untracked on purpose, with a one-line reason.

Tychus: stage only — never commit, push, or switch branches. When it is unclear whether a file belongs to the task, leave it untracked and name it in the report.

## Commits (Raynor, after gate 2)

### 1. Gather

```bash
git status --short
git diff
git diff --staged
git branch --show-current
git log --oneline -15
```

Nothing to commit → say so and stop. Untracked files left → handle them as in **Track new files** first. Commits already on the branch stay as they are; this flow never rewrites history.

### 2. Group into logical commits

- Keep coupled changes together: a change and its tests; an API and its types.
- Split independent concerns: a bug fix, a feature, a docs-only change, a CI change, a pure refactor.
- Fewer commits is better. One commit is fine when the task is one piece of work.
- Order: foundations first (shared types before their users).
- Every task path in `git status` is in exactly one commit.
- Leave out noise: IDE files, local dumps, the workspace.

### 3. Write each message (commit style)

The `git.commit_style` setting (`config.md`) picks the style: **`auto`** (default) — the repository's own style when `git log` shows a clear one, else Conventional Commits; **`conventional`** — always Conventional Commits, as below; **`plain`** — the same rules with a plain imperative subject and no `<type>(<scope>):` prefix.

```text
<type>(<scope>): <summary>

- <past-tense line: why this changed, one material point per line>

Refs: <KEY>
```

- **Subject:** ≤ 72 characters, imperative, lower case after the colon, no period. Types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `perf`, `build`, `ci`, `style`, `revert`. `<scope>` is optional and names the area (`export`, `checkout`). Add `!` after the type for a breaking change and a `BREAKING CHANGE:` line in the footer.
- **Body:** only when the subject is not enough. Explain why, not a file list. Leave it out for small commits.
- **Footer:** `Refs: PROJ-123` for Jira; `Refs: #42` for GitHub Issues (add `owner/repo` before `#` when the issues live in another repository). No footer for pasted text.
- No team names, no member names, no team "we", no workspace paths (team.md § Outside the team, no team names).
- No AI attribution: no `Co-Authored-By: Claude …` trailer, no "Generated with Claude Code" line, and no mention of Claude or another AI tool — even when the tool's own defaults add one. Add it only when the `git.ai_attribution` setting is `true` (`config.md`).
- No generic subjects: "update code", "fix issue", "changes".

### 4. Commit gate

Show the plan before anything is staged or committed:

| # | Type | Paths (short) | Subject |
|---|------|---------------|---------|
| 1 | `fix` | `src/export/` | `fix(export): stream rows to stay under the timeout` |

Then every full commit message, each in its own fenced block. Then ask (`gates.md`): **Commit as planned (recommended)** / **One commit instead** / **Change the plan — my notes** / **Don't commit**. After a change, show the new plan and messages and ask again.

Raynor asks with `AskUserQuestion`. Members never commit; when a brief asks a member for commit text, it writes drafts only.

### 5. Backup, then commit

Before the first `git add`, save a backup ref (the working tree is not changed):

```bash
SHA=$(git stash create "pre-commit-<KEY>")
[ -n "$SHA" ] && git update-ref "refs/backup/pre-commit-<key>-$(date +%s)" "$SHA"
```

Tell the user the ref name. Then for each commit, in order:

1. `git reset -q` (unstage all; files stay as they are).
2. `git add <path> ...` — the named paths of this commit only.
3. `git diff --staged --stat` — check it matches the plan.
4. `git commit -F <message-file>` (or a quoted heredoc). Never `--no-verify`.

One file whose parts belong to two commits → ask before `git add -p`, or keep it in one commit. A failing commit hook → the commit did not happen: show the error, fix the cause or ask; never skip the hook.

After the last commit: `git status --short` and `git log --oneline -<n>` in the report.

### Never

- Commit secrets or local-only files, or anything the user did not approve.
- `git add -A` / `git add .`, `--no-verify`, `reset --hard`, `git clean`, amend or rebase commits already made.
- Push without approval. The push belongs to the PR gate (`pr.md`). Never force-push.
