# Playbook: the workspace

Where the team writes its files in the user's project, and how they stay out of git. Every member reads it before writing a file.

## The workspace folder

- The folder name comes from the config key `workspace` (default `ai_workspace`; see `config.md`). `<workspace>` means that folder at the project root.
- It holds local agent output only: reports, notes, page sources, test evidence. It is **never committed**.
- `mkdir -p` a folder before you write into it. Prefer unique names (slug plus `<YYYYMMDD-HHMM>`) when runs may collide.

## Keep it out of git

The workspace and other local-only files (the private config `.claude/xelnaga.local.json`, a local env file made for a check, scratch dumps) are ignored through the clone's own exclude file, never through the project `.gitignore`.

1. Check: `git check-ignore -q <workspace>/ && echo ignored`.
2. Not ignored → add one line `/<workspace>/` to the exclude file. Find its path with `git rev-parse --git-path info/exclude` (this also works in a worktree). Add the line only when it is not already there.
3. Check again with `git check-ignore -v <workspace>/`.

Never edit `.gitignore` for local-only files. Change it only when the user asks, or when the rule is meant for the whole team of people working on the repo. When unsure whether a file is local-only or belongs to the project: Raynor asks the user (`gates.md`); members stop with `NEEDS-DECISION`.

## The team folder

- All team files for one ticket live in **`<workspace>/xelnaga/<KEY>/`**. `<KEY>` is the ticket key from `tracker.md` (`PROJ-123`, `GH-42`, or `NO-TICKET-<slug>`).
- team.md lists the files in it and who owns each one. Role playbooks name their own subfolders, always inside the team folder.
- Work in another repo (for example a service repo the ticket touches) uses that repo's `<workspace>/xelnaga/<KEY>/`, with the same exclude rule.
- The plan file is not here: Raynor keeps it outside the project (`plan.md`); `board.md` has its path.

## Inside the repo only on purpose

Write inside the repo (for example `docs/`, a README) only when the user asks for it, or when the file is meant to be committed as project documentation and the plan says so. Otherwise use the team folder.
