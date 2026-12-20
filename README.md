# Xelnaga Squad

**Xel** (short for Xelnaga) is an agent team for [Claude Code](https://claude.com/claude-code), installed as the `xelnaga` plugin. You give it one ticket — from Jira, GitHub Issues, Linear, or pasted text — and it takes the ticket to an **opened pull request**: brief, questions, plan, build, tests, review, and a final cleanup, in loops until a clear Definition of Done is met. You stay in charge: you approve the plan, the commits and the PR, and every write to your tracker.

You follow the work on a few **private pages** (claude.ai Artifacts): a ticket overview, the plan, your open actions, a code review page, Team Status, and test reports. Optional extras run through your project's own commands: an **eval on real cases** before release, and a **deploy check** after the merge.

## Requirements

- **The Claude desktop app** (Code tab). The members run in linked side-sessions, which only the desktop app has today. A plain CLI fallback is planned for a later release.
- **claude.ai Artifacts** turned on for your account (the private pages).
- **git** and the **GitHub CLI** (`gh`), logged in, for branches, PRs, and GitHub Issues.
- For Jira: the Atlassian connector in Claude, connected to your site.
- For Linear: a Linear connector in Claude. Xel reads tickets through it; a write the connector does not clearly offer is drafted for you to paste.
- Python 3.9+ (the page builders and the access check use the standard library only).

## Install

```bash
git clone https://github.com/ykh/xelnaga-squad.git ~/xelnaga-squad
claude plugin marketplace add ~/xelnaga-squad
claude plugin install xelnaga@xelnaga-squad
```

Start a new session after installing. To turn the plugin on or off per project, use the plugin settings of that project.

## Configure

Run the setup once per project:

```text
/xelnaga:setup
```

It detects what it can (git remote and branch, `gh` login, tracker tools, commit style, test and lint commands, existing config), asks up to 7 main questions (plus short follow-ups, such as the tracker's site and key) — each with the current or detected value recommended, and each can be skipped — shows the keys per file, and writes only after your yes. Run it again any time; it keeps what you do not change. When Raynor offers it on a new project, it asks only what that project is missing. Later, tell Raynor a correction in plain words ("call me Founder", "we prefer small PRs") and it asks where to save it.

The config is three JSON files, read in this order; a key missing in one falls through to the next:

1. `.claude/xelnaga.local.json` — this project, private to you, kept out of git through the clone's exclude file
2. `.claude/xelnaga.json` — this project, shared with the repo once you commit it
3. `~/.claude/xelnaga.json` — all your projects

With no config at all, the plugin works on pasted tickets with no hooks, as before. [`plugins/xelnaga/config/xelnaga.example.json`](plugins/xelnaga/config/xelnaga.example.json) shows every key; you can also write the files by hand.

| Key | What it sets |
|-----|--------------|
| `title` | What Xel calls you in chat, reports, and pages (default `CTO`) |
| `language` | The language and style of Xel's own text (default plain English); commits, PRs, and tracker text follow the project |
| `principles` | Up to 10 short working preferences, such as "keep pull requests small" |
| `projects_dir` | Where your projects sit |
| `setup` | `defaults` when you chose to skip setup in this project, `done` when setup had nothing else to save here; either way setup is not offered again in this project |
| `workspace` | Xel's folder at the project root (default `ai_workspace`, kept out of git) |
| `tracker.type` | `jira`, `github`, `linear`, or `text` |
| `tracker.jira` | `site`, `projects`, and field **names** (`story_points`, `qa_story_points`, `tests_sample`, `product_owner`, `quality_owner`), the Ready for QA status, estimate labels |
| `tracker.github` | `repo`, and labels for Ready for QA and story points |
| `tracker.linear` | `team`, the Linear team key (for example `ENG`) |
| `tracker.description` | Your own words about another tracker (one line); tickets then come as pasted text |
| `estimates` | `who` (`dev+qa` by default, `one`, or `none`), `scale` (default `[1, 2, 3, 5, 8]`, labels such as `["XS", "S", "M", "L", "XL"]`, or `days`), `split_at` (default the top of the scale) |
| `git` | `base_branch`, `branch_pattern`, `commit_style` (`auto`, `conventional`, `plain`), `ai_attribution` (default `false`) |
| `environments` | `default`, and per environment: `settings_file` (for env parity), `health` (URLs or a command), `logs` (a read-only command for error counts) |
| `hooks.e2e` | How to run your E2E tests: `{"command": "…"}` or `{"skill": "plugin:skill"}` |
| `hooks.deploy` | How to deploy a merged commit (`{env}`, `{ref}`) |
| `hooks.eval_data` | How to export real cases for an eval, read-only (`{since}`, `{limit}`, `{out}`) |
| `access_checks` | Per environment, targets to check before remote work: `url`, `tcp`, or `command` |

**A hook left empty means that step is skipped** — never improvised — and the pages say so. Values like `${STAGING_URL}` come from your own environment; the config never holds secrets. The full key list, with defaults, where each key is saved, and how the files merge, is in [`plugins/xelnaga/playbooks/config.md`](plugins/xelnaga/playbooks/config.md).

### Tests

The config resolver and setup's detect script have stdlib tests in `tests/` at the repo root (they do not ship with the plugin):

```bash
python3 -B -m unittest discover -s tests -v
```

They use temporary folders and set `XELNAGA_USER_CONFIG`, so they never touch your real `~/.claude/xelnaga.json`.

## Run

Open a session in the desktop app, in your project folder (or with no folder: Raynor then suggests one), and type one of:

```
/xelnaga:raynor PROJ-123
/xelnaga:raynor #42
/xelnaga:raynor <paste the ticket text>
```

Raynor then:

1. starts the members in linked side-sessions (you see them in the sidebar);
2. gets a **brief** from Horner, with a check that every source can be read, then a **questions round** — every question lands on your **Open Actions** page, and no plan is approved while a blocking question is open;
3. writes the **plan**, shows it on the **Plan** page, and asks you to approve it (**gate 1**);
4. **loops** — Tychus builds, Nova tests and Zeratul reviews in parallel, Horner checks every acceptance criterion, Raynor triages — until the Definition of Done is met;
5. runs **one cleanup pass** over the whole diff;
6. asks you before **commit + PR** (**gate 2**), and shows you every commit message and the PR text first.

Other commands:

```
/xelnaga:raynor explain            # a short readiness report, or a ticket briefing before work
/xelnaga:raynor eval PROJ-123      # eval on real cases (needs the eval_data hook)
/xelnaga:raynor deploy PROJ-123    # deploy and check (needs the deploy hook; never production)
/xelnaga:izsha                     # the Overview Report across all your tickets
```

## Xel's members

Each member has a StarCraft name, so nobody confuses a member with real people on your team. Session titles add a one-letter role tag, for example `Q-Nova · PROJ-123`, so you recall the role at a glance.

| Member | Role |
|--------|------|
| **Raynor** (T) | Tech Lead — runs in your main session: plans, routes work, triages, owns the gates and the Definition of Done. The only one who commits, opens PRs, or writes to the tracker, and only after your yes |
| **Horner** (P) | Product Owner — brief, sources, acceptance criteria, estimate, acceptance check each loop |
| **Tychus** (D) | Developer — the only member who edits code; unit tests; never commits |
| **Nova** (Q) | QA — test design, unit and E2E runs, the deploy check, test reports |
| **Zeratul** (C) | Code Reviewer — read-only review with six 1–10 scores; your **Code Changes** page |
| **Ada** (M) | Delivery Manager — your Ticket Overview and Team Status pages, loop digests, a status desk you can ask |
| **Artanis** (E) | Evaluator (optional) — compares the old and new build on real cases, locally, with Claude as judge |
| **Izsha** (A) | Your assistant, outside any one ticket — one **Overview Report** across all tickets on this machine |

Only Raynor and Izsha are commands. The other members are started by Raynor and read their role files by path. Their shared know-how lives in **playbooks** — plain files under `plugins/xelnaga/playbooks/` and `skills/<member>/playbooks/` (planning, git, PRs, engineering, code docs, review, test design, test reports, estimates, evals, pages, gates). Playbooks never run on their own.

## Your pages

Each page is private, has one owner, and keeps one link that never changes. Raynor shows each new page in its chat; ask "pages?", "status?", "actions?", or "changes?" at any time.

| Page | What it shows |
|------|---------------|
| **Ticket Overview** | the whole ticket, quickly: problem, acceptance criteria and gaps, scope, risks |
| **Plan** | the current plan with its version stamp, what you approve, a change map, and the plain plan file |
| **Open Actions** | everything a person must answer, check, do, follow, or run — answer with Approve · Skip · Comment and send all answers back to Raynor at once; copy questions for others in your own voice |
| **Code Changes** | why each change is needed, examples of each changed function, who calls it, and every changed line with a note |
| **Team Status** | the stage, what waits for you, one card per member, decisions, issues |
| **Test Report (Nova)** | a section per loop, newest first |
| **Test Report (Artanis)** | the eval on real cases, a section per run |
| **Test Report (QA)** | for your QA team and product owner after a deploy (no member names); you share it |
| **Readiness Report** | a short readiness page, on request |

Xel's working files live in `<workspace>/xelnaga/<KEY>/` (`board.md`, `brief.md`, member reports per loop, `actions.md`, …).

## Safety rules Xel keeps

- Nothing is committed, pushed, posted, or written to your tracker without your approval of the exact content.
- Shared environments are read-only; deploys run only through your `deploy` hook, never to production.
- Production data is read only by Artanis, only through your `eval_data` hook, after you approve the eval plan; replays run locally.
- No secrets, tokens, or customer personal data on pages, in reports, or in chat. Env values are never printed.
- A remote tool that cannot be reached stops that step at once — no workaround — and Raynor asks you to fix the access.

## Limits

- One ticket per Raynor session; run several sessions for several tickets.
- Not supported yet: the plain CLI (no linked sessions), Cursor, production releases.

## License

[MIT](LICENSE)

## Names

Xelnaga Squad is a fan project: its name and its members' names are a tribute to StarCraft, from a long-time fan of Blizzard and its games. It is a non-commercial project and is not affiliated with, endorsed by, or sponsored by Blizzard Entertainment. StarCraft and the names of its characters and races are trademarks of Blizzard Entertainment.
