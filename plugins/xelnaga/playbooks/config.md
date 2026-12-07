# Playbook: the project config

Every member reads the same config before its first task. It tells the team which tracker the project uses, which environments exist, and which project commands run the E2E tests, the deploy, and the eval data export.

## Where it lives

1. `<project>/.claude/xelnaga.json` — the project's own config. It wins.
2. `~/.claude/xelnaga.json` — the user's default for all projects.
3. Neither exists → use the defaults below and tell the user once: "No Xelnaga config found; using defaults. Copy `<plugin>/config/xelnaga.example.json` to `.claude/xelnaga.json` to set the tracker and hooks."

Read the project file first; take a missing key from the user file, then from the defaults. Never write either file unless the user asks.

Raynor reads the config at the start of each ticket and writes a one-line summary on `board.md` (`Config:` line): the file used, the tracker, and which hooks are set. Members read the same file; Raynor's brief gives its path.

## Keys

| Key | Default | Meaning |
|-----|---------|---------|
| `workspace` | `ai_workspace` | The team folder at the project root (see `workspace.md`). |
| `tracker.type` | `text` | `jira`, `github`, or `text`. Pasted ticket text always works, whatever the type. See `tracker.md`. |
| `tracker.jira.site` | — | The Jira site, for example `your-company.atlassian.net`. |
| `tracker.jira.projects` | `[]` | Project keys the team works in. |
| `tracker.jira.fields.*` | empty | Field **names** as Jira shows them: `story_points`, `qa_story_points`, `tests_sample`, `product_owner`, `quality_owner`. Find the field id by name at run time; never hard-code ids. |
| `tracker.jira.statuses.ready_for_qa` | `Ready for QA` | The status after a healthy deploy check. |
| `tracker.jira.estimate_labels.dev` / `.qa` | empty | Labels that mark a ticket as already estimated. |
| `tracker.github.repo` | the `origin` remote | `owner/name` of the issue tracker. |
| `tracker.github.labels.ready_for_qa` | empty | Label to add after a healthy deploy check. |
| `tracker.github.labels.estimate_prefix` | empty | Label prefix for story points, for example `points:` → `points:3`. |
| `git.base_branch` | the repo's default branch | Base for diffs, branches, and PRs. |
| `git.branch_pattern` | `<type>/<key>-<short-description>` | See `git.md`. |
| `environments.default` | — | The environment for env parity and deploys when the plan does not name one. |
| `environments.list.<env>.settings_file` | empty | An env file with the settings of that environment (for env parity). Read key names only; never print values. |
| `environments.list.<env>.health` | `[]` | Health URLs, or one read-only command, for the post-deploy check. |
| `environments.list.<env>.logs` | empty | A read-only command that prints recent error lines of that environment, for the post-deploy error count. |
| `hooks.e2e` | `{}` | How to run the project's E2E tests. |
| `hooks.deploy` | `{}` | How to deploy a merged commit to an environment. |
| `hooks.eval_data` | `{}` | How to export real cases for an eval. |
| `access_checks.<env>` | `[]` | Targets to check before remote work: `{ "name", "url" }`, `{ "name", "tcp": "host:port" }`, or `{ "name", "command" }`. |

## Hooks

A hook is one of:

- `{ "command": "<shell command>" }` — run it from the project folder. Placeholders: `deploy` gets `{env}` and `{ref}`; `eval_data` gets `{since}`, `{limit}`, and `{out}`; `e2e` gets `{env}` (`local` for local runs) and `{cases}` (a file with the case IDs to run).
- `{ "skill": "<plugin>:<skill>" }` — follow that skill. Answer its questions from the plan and Raynor's brief; when they do not answer one, stop with `NEEDS-DECISION`.
- `{}` or missing — **not set**.

**A hook that is not set means the step is skipped, never improvised.** Do not write your own E2E script, deploy by hand, or query production yourself. Write "Skipped — no `<hook>` hook in the config" in your report, on the board, and on every page that would show the step's result. The Definition of Done treats a skipped step as "not in scope", and the plan says so at gate 1.

Run a hook command once per task. When it fails, report the command and the error (with secrets masked) and stop with `BLOCKED`; never retry in a loop.

## Values and secrets

- `${VAR}` inside a value is read from the user's environment at run time. The config never holds secrets, tokens, or passwords.
- Never print a value from the environment or from a `settings_file`. Reports and pages name keys only.
- When a value the step needs is missing, say which key, and stop that step with `NEEDS-DECISION`.
