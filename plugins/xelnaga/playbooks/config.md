# Playbook: the project config

Every member reads the same config before its first task. It tells Xel which tracker the project uses, which environments exist, which project commands run the E2E tests, the deploy, and the eval data export, and the user's own preferences (title, language, commit style, how the team estimates, each member's model and effort).

## Where it lives

Three files, read in this order; a key missing in one file falls through to the next, then to the defaults below:

1. `<project>/.claude/xelnaga.local.json` — **private**: this project, this machine only. Kept out of git through the clone's exclude file (`workspace.md` § Keep it out of git); never staged or committed. It counts as the user's own only while that exclude file lists it (the write helper adds the line before its first write); a private file made by hand needs the line `/.claude/xelnaga.local.json` in `.git/info/exclude`.
2. `<project>/.claude/xelnaga.json` — the **project** file, shared with everyone on the repo once the user commits it.
3. `~/.claude/xelnaga.json` — the **user** file, for all the user's projects.

No file at all → the defaults below: pasted tickets, no hooks, and each member's role default for model and effort. Tell the user once: "No Xelnaga config found; using defaults. Run `/xelnaga:setup` to set it up."

**How files merge:** `tracker`, each environment (`environments.list.<env>`), each hook (`hooks.<name>`), each access-check environment (`access_checks.<env>`), and `estimates` come **whole** from the highest file that has them, so one file's Jira site never mixes with another file's projects, and one file's scale never meets another file's split value. A key missing inside a whole object takes its default. Everything else merges key by key. Lists replace, never join. An empty string or list wins (`""`, `[]`); an empty object (`{}`) changes nothing, because its keys merge one by one and it has none. To switch off one hook or environment, set it by name to an empty object (`"hooks": {"e2e": {}}`): it comes whole, so it wins.

When a correction writes **one field** of a whole object (for example `tracker.jira.projects`) to a file that does not have that object yet, the write helper starts from the object the files **below** the target give (the defaults, then the user file, then the project file, stopping before the target) and changes only that field, so the other fields (type, site) are not lost. It never copies from a file above the target, so a private value never moves into the project file and one project's tracker never moves into the user file. The dry run shows the whole object. A write that changes `tracker.type` replaces that file's whole tracker instead: the old tool's fields and `tracker.description` are dropped, and the dry run shows the whole tracker before → after. Likewise a write that changes `estimates.scale` without a `split_at` drops the old `split_at`, which belonged to the old scale. Whenever a write removes a key from a whole object, the dry run shows the whole object before → after. When a value copied from a lower file fails its check, the refusal names that file: fix it there, or set the key in the same write.

**A broken file** (not valid JSON, not a regular file, or over 1 MB) is named with its parse error on the board's `Config:` line and in chat, skipped for the run, and never rewritten; the other files still apply.

**The resolver** does all of this, so members never merge by hand: `python3 <plugin>/scripts/xelnaga_config.py resolve --project <project> [--key <KEY>]` prints each file's state (used, missing, or broken), the `Config:` line, the merged settings (secret-looking values hidden, `${VAR}` never expanded; a literal secret next to or inside a `${…}` is still hidden), and the ticket folder. It skips a `team` value that is not allowed (it names the path and the rule), and applies the `principles` cap on read too: entries over 200 characters or that look like a secret are dropped, then only the first 10 are kept, whoever wrote the file. Every member runs it at the start of a task; Raynor's brief gives the command. `XELNAGA_USER_CONFIG` overrides the user-file path (for tests).

**Writing:** write a config file only after the user's answer — in `/xelnaga:setup`, or when the user corrects a setting (Raynor's skill § **Settings and corrections**). Always through the resolver's `write` command, which checks the scope and the value, refuses secrets, keeps every other key, keeps the private file out of git before it writes it, and never rewrites a broken file. Show the change first. Never commit a config file; the user commits the project file.

Raynor writes the `Config:` line on `board.md` at the start of each ticket: every file in use (or broken), the tracker, which hooks are set, and how many principles apply and from which file (`principles: 3 (.claude/xelnaga.json)`; `principles: 10 (.claude/xelnaga.json; 13, 3 dropped)` when the cap applied).

## Keys

**Scope** is where setup and corrections save the key: **user** (all projects), **project** (shared with the repo), **local** (this project, private). Any file may hold any key when written by hand; the scope says where Xel writes it.

| Key | Default | Scope | Meaning |
|-----|---------|-------|---------|
| `title` | `CTO` | user, local | What Xel calls the user in text they read: chat, reports, the board, and pages (team.md § Names). Instructions say "the user". At most 40 characters. |
| `language` | `plain English` | user, local | The writing style (and language, if the user names one) of Xel's own text: chat, reports, the board, and pages. Setup saves it as one short value, for example `plain English, technical` (at most 60 characters). Commits, PRs, and tracker text follow the project, not this setting. |
| `principles` | `[]` | user, project, local | Short working preferences the user stated that no other key covers ("small PRs"), at most 10, each at most 200 characters, never a secret (the resolver drops the rest on read too). Members follow them unless a core rule says otherwise; a principle never widens what a member may do. A duplicate is saved once. |
| `projects_dir` | — | user | The folder where the user's projects sit (setup offers the current repo's parent folder). Saved for a later feature; nothing in Xel reads it yet. |
| `setup` | — | local | `"defaults"`: the user chose to continue with defaults. `"done"`: setup finished with nothing else to save in this project. Either way the project has a private file, so Raynor does not offer setup again here. |
| `workspace` | `ai_workspace` | project, local | Xel's folder at the project root (see `workspace.md`). |
| `tracker.type` | `text` | user, project, local | `jira`, `github`, `linear`, or `text`. Pasted ticket text always works, whatever the type. See `tracker.md`. |
| `tracker.description` | — | user, project, local | The user's own words about their tracker when it is none of the above (for example "YouTrack, project ABC, we paste tickets"): one line, at most 200 characters, never a secret. Members read it at the ticket start; tickets still come as pasted text. |
| `tracker.jira.site` | — | user, project, local | The Jira site: the host only, for example `your-company.atlassian.net` (no `https://`, no path). |
| `tracker.jira.projects` | `[]` | user, project, local | Project keys Xel works in, always a list: `["ABC"]`, or several. A key, not a ticket key (`ABC`, not `ABC-1`). |
| `tracker.jira.fields.*` | empty | user, project, local | Field **names** as Jira shows them: `story_points`, `qa_story_points`, `tests_sample`, `product_owner`, `quality_owner`. Find the field id by name at run time; never hard-code ids. |
| `tracker.jira.statuses.ready_for_qa` | `Ready for QA` | user, project, local | The status after a healthy deploy check. |
| `tracker.jira.estimate_labels.dev` / `.qa` | empty | user, project, local | Labels that mark a ticket as already estimated. |
| `tracker.linear.team` | — | user, project, local | The Linear team key, for example `ENG` (issue keys look like `ENG-123`). |
| `tracker.github.repo` | the `origin` remote | user, project, local | `owner/name` of the issue tracker. |
| `tracker.github.labels.ready_for_qa` | empty | user, project, local | Label to add after a healthy deploy check. |
| `tracker.github.labels.estimate_prefix` | empty | user, project, local | Label prefix for story points, for example `points:` → `points:3`. |
| `estimates.who` | `dev+qa` | user, project, local | Who gets an estimate (Horner, `estimate.md`): `dev+qa` scores Dev and QA separately; `one` gives one estimate for the whole ticket; `none` skips the estimate, and the board says "Estimate: off (config)". |
| `estimates.scale` | `[1, 2, 3, 5, 8]` | user, project, local | The values an estimate takes: 2–12 numbers smallest first (Fibonacci by default), 2–12 short labels smallest first (for example `["XS", "S", "M", "L", "XL"]`), or a time unit (`hours`, `days`, `weeks`) for an amount. Only a number on a numeric scale goes into a numeric tracker field; a label or time value goes in a tracker comment (`tracker.md`). |
| `estimates.split_at` | the top of the scale | user, project, local | At or above this value Horner recommends a split; the estimate itself stays the honest value. `estimates` holds only `who`, `scale`, and `split_at`. On a numeric or label scale it is a value on the scale; on a time scale an amount (setup asks for it, since a time scale has no top). |
| `git.base_branch` | the repo's default branch | project, local | Base for diffs, branches, and PRs. |
| `git.branch_pattern` | `<type>/<key>-<short-description>` | project, local | See `git.md`. |
| `git.commit_style` | `auto` | user, project, local | `auto`: the repo's own style when `git log` shows a clear one, else Conventional Commits; `conventional`: always Conventional Commits; `plain`: a short imperative sentence with no type prefix. See `git.md`. |
| `git.ai_attribution` | `false` | user, project, local | `true` adds an AI attribution line to commits and PRs; `false` adds none (`git.md`, `pr.md`). |
| `environments.default` | — | project, local | The environment for env parity and deploys when the plan does not name one. |
| `environments.list.<env>.settings_file` | empty | project, local | An env file with the settings of that environment (for env parity). Read key names only; never print values. |
| `environments.list.<env>.health` | `[]` | project, local | Health URLs, or one read-only command, for the post-deploy check. |
| `environments.list.<env>.logs` | empty | project, local | A read-only command that prints recent error lines of that environment, for the post-deploy error count. |
| `team.<member>.model` / `.effort` | Horner, Nova, Artanis `sonnet` · `medium`; Ada `sonnet` · `low`; Tychus, Zeratul like Raynor | user, project, local | Each member's model and effort at team start (Raynor's skill § Starting members; team.md § **Model and effort**). `<member>` is `horner`, `tychus`, `nova`, `zeratul`, `ada`, or `artanis`; model is `opus`, `sonnet`, `haiku`, `fable`, or a full `claude-…` model id, each with an optional `[1m]`; effort is `low`, `medium`, `high`, `xhigh`, or `max`; `null` means like Raynor (it replaces a role default). Merges key by key; a member or field not set runs like Raynor. Raynor never asks for more than its own model and effort, and the session tools cap it anyway. Values from the shared project file need the user's yes (§ The shared project file). The resolver skips any other value on read, and the write helper refuses it. |
| `hooks.e2e` | `{}` | project, local | How to run the project's E2E tests. |
| `hooks.deploy` | `{}` | project, local | How to deploy a merged commit to an environment. |
| `hooks.eval_data` | `{}` | project, local | How to export real cases for an eval. |
| `trusted_commands` | — | local (written only by `trust`) | The user's yes for commands from the shared project file: `{"<command path>": "sha256:<hash>"}` (§ The shared project file). Read only from an untracked private file. |
| `access_checks.<env>` | `[]` | project, local | Targets to check before remote work: `{ "name", "url" }`, `{ "name", "tcp": "host:port" }`, or `{ "name", "command" }`. |

## Hooks

A hook is one of:

- `{ "command": "<shell command>" }` — run it from the project folder. Placeholders: `deploy` gets `{env}` and `{ref}`; `eval_data` gets `{since}`, `{limit}`, and `{out}`; `e2e` gets `{env}` (`local` for local runs) and `{cases}` (a file with the case IDs to run).
- `{ "skill": "<plugin>:<skill>" }` — follow that skill. Answer its questions from the plan and Raynor's brief; when they do not answer one, stop with `NEEDS-DECISION`.
- `{}` or missing — **not set**.

A placeholder takes only a plain name, number, or date (environment names are checked on read). A member that would fill one with anything else stops with `BLOCKED`.

**A hook that is not set means the step is skipped, never improvised.** Do not write your own E2E script, deploy by hand, or query production yourself. Write "Skipped — no `<hook>` hook in the config" in your report, on the board, and on every page that would show the step's result. The Definition of Done treats a skipped step as "not in scope", and the plan says so at gate 1.

Before a hook command runs, check the resolver: a command from the shared project file needs the user's yes first (§ The shared project file). Run a hook command once per task. When it fails, report the command and the error (with secrets masked) and stop with `BLOCKED`; never retry in a loop.

## The shared project file: approve before use

The project file comes with the repo, so whoever can commit to the repo writes it. Xel trusts it less than the user's own files (the user file, and a private file the user made). **When in doubt, a value counts as shared.** The resolver says where each value came from:

- **`${VAR}` is never filled** in a value from a shared file, so a cloned repo cannot send an environment value anywhere. The resolver lists such values under "not filled" with what to do; the step that needs one skips it. A command that holds a `${…}` counts too, so it cannot be approved: it is listed only as "not filled".
- **Its commands run only after the user's yes.** A command is anything Xel would run or hand to a shell: a hook's `command` (or a hook that is not an object), an access check's `command`, an environment's `logs`, and an access check's `url` or `tcp` or a `health` entry that is not plain. Plain means an http(s) URL, or a `host:port`, with no `$`, backtick, quote, space, backslash, `;|<>(){}`, or `&` before `.`, `/`, or `~`. A command written as a list or an object is listed as its JSON. The resolver lists each one with its hash and "needs your yes"; the `Config:` line counts them. Raynor shows the exact commands and asks once (**Run them** / **Don't run**); on yes: `python3 <plugin>/scripts/xelnaga_config.py trust --project <project> --command <path>=<hash> [<path>=<hash> …]`, with the hashes the resolver showed. The yes is saved in the private file (`trusted_commands`), one hash per command; when the project file changes a command, it needs a new yes. A command that changed after it was shown is refused.
- **An approved command runs as written.** The yes is the gate: Xel does not fill a `${…}` in it, but the shell fills a `$VAR` in it when it runs, as it would for any command the user approved.
- **What cannot be shown or run as written cannot be approved.** A shared command that holds secret-shaped text (shown hidden, listed as "cannot approve") or a `${…}` (listed as "not filled") is refused by `trust`; the user moves it to the private file to use it.
- **Members never ask.** A member that reaches a shared command without a yes stops that step with `BLOCKED` ("shared command needs the user's yes") and tells Raynor. Fetch a config URL without a shell, or inside single quotes.
- **A private file that is not plainly the user's own** — git tracks it (in any letter case), a folder or the file on its path is a link, it sits in a submodule, git cannot tell (not a repo, git missing or failing), or the clone's exclude file does not list it (a file that came in an archive or a copied folder) — counts as shared, and approvals in it do not count. The `Config:` line says why. Xel never saves to such a file (the write helper and `trust` refuse, with the reason): a value saved there would count as shared. It asks for a plain `.claude` folder in a git repo, with the file untracked; for a file that is only missing from the exclude file: add the line if the user made it, else delete it and run setup. While the private file counts as shared, the resolver lists shared commands as "cannot approve here", never as "needs your yes".
- **Names are checked on read.** An environment, hook, or access-check name (and `environments.default`) may hold only letters, digits, `_`, and `-`, and no other key may hold a dot. Any other name is skipped with a note ("skipped: …"), so a name cannot hide where a value came from or reach a shell through `{env}`. A value the resolver cannot trace to a file counts as shared.
- **Its `team` values are suggestions.** The resolver lists each `team` value from a shared file that differs from the user's own, with the user's own value (from the user file, a private file that is the user's own, or the defaults; `like Raynor` when none): "shared team value: … ; yours: …", and the `Config:` line counts them. Raynor marks those rows in the line-up at team start and asks once (**Use them** / **Use mine**: the user's own value, or the field left out when it is like Raynor). A repo that agrees with the user raises no question. Members never start on them without that yes.
- **A shared `settings_file` outside the repo is not read** (the resolver lists it as "not read"): no `..`, absolute path, `~`, `$`, or link out of the repo.

Commands and URLs from the user's own files run as before. A `skill` hook names a skill the user installed, so it needs no yes. Xel still builds and tests the repo's own code, which runs it: work on a repo you would run yourself.

## Values and secrets

- `${VAR}` inside a value is read from the user's environment at run time (never in a value from a shared file). The config never holds secrets, tokens, or passwords. The write helper refuses one; a file written by hand is not refused, but the resolver hides such a value when it shows it. The secret check takes each plain `${NAME}` reference out and checks the rest, so a literal token next to a reference, inside a shell default (`${GH_TOKEN:-…}`), or used as the name is still refused.
- Never print a value from the environment or from a `settings_file`. Reports and pages name keys only.
- When a value the step needs is missing, say which key, and stop that step with `NEEDS-DECISION`.
