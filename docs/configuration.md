# Configuration

Xel reads its settings from up to three JSON files. `/xelnaga:setup` writes them for you; you can also write them by hand. The complete reference — every key, its default, and where it is saved — is the config playbook, [`plugins/xelnaga/playbooks/config.md`](../plugins/xelnaga/playbooks/config.md). This page is the short version.

## Setup

```text
/xelnaga:setup
```

Setup detects what it can: the git remote and branch, the `gh` login, tracker tools, the commit style, test and lint commands, and any existing config. It then asks up to 7 main questions, plus short follow-ups such as the tracker's site and key. Each question shows the current or detected value as the recommended answer, and each can be skipped. Setup shows the keys per file and writes only after your yes.

- **Run it again any time.** It keeps what you do not change.
- **On a new project,** Raynor offers setup, and it asks only what that project is missing.
- **Corrections later:** tell Raynor in plain words ("call me Founder", "we prefer small PRs"). Raynor asks where to save the change.

## The three files

Read in this order; a key missing in one file falls through to the next, then to the defaults:

| # | File | Scope |
|---|------|-------|
| 1 | `.claude/xelnaga.local.json` | this project, private to you, kept out of git through the clone's exclude file (a file you make by hand needs the line `/.claude/xelnaga.local.json` in `.git/info/exclude`) |
| 2 | `.claude/xelnaga.json` | this project, shared with the repo once you commit it |
| 3 | `~/.claude/xelnaga.json` | all your projects |

With no config at all, Xel works on pasted tickets with no hooks. [`plugins/xelnaga/config/xelnaga.example.json`](../plugins/xelnaga/config/xelnaga.example.json) shows every key.

**How files merge:** the tracker, each environment, each hook, each access-check environment, and `estimates` come **whole** from the highest file that has them. Everything else merges key by key. Lists replace, never join.

## Keys

| Key | What it sets |
|-----|--------------|
| `title` | What Xel calls you in chat, reports, and pages (default `CTO`) |
| `language` | The language and style of Xel's own text (default plain English); commits, PRs, and tracker text follow the project |
| `principles` | Up to 10 short working preferences, such as "keep pull requests small" |
| `projects_dir` | Where your projects sit (saved for a later feature) |
| `setup` | `defaults` when you skipped setup in this project, `done` when setup had nothing else to save; either way setup is not offered again here |
| `workspace` | Xel's folder at the project root (default `ai_workspace`, kept out of git) |
| `tracker.type` | `jira`, `github`, `linear`, or `text` |
| `tracker.jira` | `site`, `projects`, field **names** (`story_points`, `qa_story_points`, `tests_sample`, `product_owner`, `quality_owner`), the Ready for QA status, estimate labels |
| `tracker.github` | `repo`, and labels for Ready for QA and story points |
| `tracker.linear` | `team`, the Linear team key (for example `ENG`) |
| `tracker.description` | Your own words about another tracker (one line); tickets then come as pasted text |
| `team` | Each member's model and effort at team start, for example `{"tychus": {"model": "opus", "effort": "high"}, "ada": {"model": "haiku"}}`. Members: `horner`, `tychus`, `nova`, `zeratul`, `ada`, `artanis`. Model: `opus`, `sonnet`, `haiku`, `fable`, or a full `claude-…` id, with an optional `[1m]`; effort: `low` to `max`; `null` sets a member back to "like Raynor". Defaults: Horner, Nova and Artanis on `sonnet` at `medium`, Ada on `sonnet` at `low`, Tychus and Zeratul like Raynor. Never above Raynor's own model and effort, at the start or later. Raynor shows the line-up at team start and changes it only with your yes |
| `estimates` | `who` (`dev+qa` by default, `one`, or `none`), `scale` (default `[1, 2, 3, 5, 8]`, labels such as `["XS", "S", "M", "L", "XL"]`, or `days`), `split_at` (default the top of the scale) |
| `git` | `base_branch`, `branch_pattern`, `commit_style` (`auto`, `conventional`, `plain`), `ai_attribution` (default `false`) |
| `environments` | `default`, and per environment: `settings_file` (for env parity), `health` (URLs or a command), `logs` (a read-only command for error counts) |
| `hooks.e2e` | How to run your E2E tests: `{"command": "…"}` or `{"skill": "plugin:skill"}` |
| `hooks.deploy` | How to deploy a merged commit (`{env}`, `{ref}`) |
| `hooks.eval_data` | How to export real cases for an eval, read-only (`{since}`, `{limit}`, `{out}`) |
| `access_checks` | Per environment, targets to check before remote work: `url`, `tcp`, or `command` |

**A hook left empty means that step is skipped**, never improvised, and the pages say so.

## Values, secrets, and the shared project file

- `${STAGING_URL}`-style values come from your own environment. The config never holds secrets: the write helper refuses anything that looks like one, and the resolver hides such values when it shows them.
- The project file comes with the repo, so Xel trusts it less than your own files:
  - a `${VAR}` in a value from the project file is **never filled**;
  - a command from it (a hook, a `logs` or `health` command, an access-check command, or a URL that is not plain) runs **only after your yes**, and only as you saw it. A command that holds secret-shaped text (shown hidden) or a `${…}` cannot be approved. Your yes is saved in your private file, one hash per command. When the project file changes a command, Raynor asks again. An approved command runs as written, so the shell fills any `$VAR` in it;
  - a `team` value from it is only a suggestion: Raynor marks it in the line-up and asks once whether to use it or yours;
  - a `settings_file` from it that points outside the repo is not read.
- A private file that came with the repo (tracked by git, behind a link, or in a submodule), that the clone's exclude file does not list, or where git cannot tell, counts as shared, and Xel does not save to such a file; it says why. A value the resolver cannot trace to a file counts as shared too.
- Environment, hook, and access-check names may hold only letters, digits, `_`, and `-`; another name is skipped with a note.

Details: [`config.md` § The shared project file](../plugins/xelnaga/playbooks/config.md#the-shared-project-file-approve-before-use).

## Tests

The config resolver, setup's detect script, the trust rules, and the Open Actions builder have standard-library tests in `tests/` (they do not ship with the plugin):

```bash
python3 -B -m unittest discover -s tests -v
```

They use temporary folders and set `XELNAGA_USER_CONFIG`, so they never touch your real `~/.claude/xelnaga.json`.
