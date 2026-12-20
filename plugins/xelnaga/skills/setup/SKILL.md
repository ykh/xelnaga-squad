---
name: setup
description: Xelnaga setup — shape Xel (the Xelnaga squad) to your own setup in a few questions. Detects what it can (git remote and branch, gh login, tracker tools for Jira, GitHub or Linear, commit style, test and lint commands, existing config), asks up to 7 main questions (plus short follow-ups such as the tracker's site and key) with the current or detected value recommended, shows the keys per file, and writes the config files only after your yes. Safe to run again. Run /xelnaga:setup.
disable-model-invocation: true
---

# Xelnaga — setup (`/xelnaga:setup`)

You set up the Xelnaga config for the user in this project: detect, ask, show, write after a yes, and sum up. The config playbook (`${CLAUDE_PLUGIN_ROOT}/playbooks/config.md`) has the three files, their order, and every setting with its default and scope. You never change the core of the team (its gates, reviews, and rules); setup only sets the settings that playbook lists.

**Tools:** `Bash` (the two scripts, and read-only `gh issue list` / `gh issue view` for row 5), `Read`, `AskUserQuestion`, and, for row 5 only, the tracker's **read** tools found in § 1 step 2 — never a tracker write. Every Claude Code client has these; no desktop-only tools.

**Words:** in the questions and the summary, call the members "Xel", not "the team".

**Two kinds of run.** The **offered run** is Raynor's first-run offer on a new project; Raynor says so when it hands over. It asks only what is missing. The **user run** is `/xelnaga:setup` typed by the user. It asks every row, with the current value recommended.

Scripts (use the absolute plugin folder):
- Detect: `python3 ${CLAUDE_PLUGIN_ROOT}/skills/setup/detect.py --project <project>` — read-only, local, JSON out.
- Resolve and write: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/xelnaga_config.py resolve --project <project>` and `… write --file <local|project|user> --set KEY=VALUE … [--dry-run]`. The write helper checks each setting's scope and value, refuses secrets, keeps every key it does not change, never rewrites a broken file, and keeps the private file out of git before it writes it. It refuses the private file when that file would count as shared (tracked by git, behind a link, in a submodule, not in a git repo, or already there but not listed in the clone's exclude file); show the user its reason and offer the user file or the project file instead.

## 1. Detect and read

1. Run detect and resolve. Note each item that `detect.py` found (`value`) and each it could not (`ask` with `why`).
2. **Tracker tools** (detect cannot see them): look at the tools in this session by **name suffix**, never by server name — Jira: a tool ending in `getJiraIssue` or `searchJiraIssuesUsingJql`; GitHub: `gh_login` found, or a tool ending in `issue_read` or `get_issue`; Linear: a connector the session names Linear (its name or its tools' descriptions say Linear), whose tools then do not count for GitHub. A server that needs authentication counts as **not found**.
3. **A broken config file** (`broken: <error>` in resolve): tell the user the file and the parse error in one line, say it stays as it is, and go on with the other files. Never fix, rewrite, or overwrite it, and never write a setting to that file.
4. In the offered run, nothing detected with certainty is asked: a found remote, branch, or commit style is used as it is. In the user run and the fallback, a detected value is the recommended option.
5. **User file already set** (resolve shows the user file `used`, for example from setup on another project): read it, so each row knows its current value. In the offered run its rows are skipped where it has the key, and the summary names those values "from your user file, all projects".

## 2. Ask — at most 7 main questions

Ask with `AskUserQuestion` (up to 4 per call), recommended option first, marked "(recommended)". The options are the ones this skill names, never built from the user's memory, CLAUDE.md, or other private context. Never add an "Other" option: the question tool always adds a free-text one. Every option is a real value or **Skip**, never one that only points to the free-text answer ("Your name — type it below"); the question itself says what to type. The recommendation is the **current value** when the config has one (a re-run), else the detected value, else the default. With no file setting a key, its default is its current value. Every question can be skipped; a skipped question, or an answer equal to the current value, keeps it and writes nothing, in every file.

- **User run:** ask every row (row 4 only for Jira or Linear).
- **Order:** rows 1–3 in the first card call; row 4 in the reply text when it applies; then row 5 with the rest (rows 6–8) in the next card call, so row 5 can read the tracker that rows 3–4 named. When row 3 is not asked, row 5 may go in the first call.
- **Offered run:** ask a row only when its **When** column holds. If that leaves no question, ask the project rows (3, 5, 6, 7) with their current values, so the user sees what Xel will use.

| # | Question | When (offered run) | Recommended | Saved to (default) |
|---|----------|------|-------------|--------------------|
| 1 | What should Xel call you? Options: the current `title` and `CTO`; when they are the same (or no title is set), `CTO` and **Skip**. A typed title is saved as typed. | the user file has no `title` | current `title`, else `CTO` | user file |
| 2 | How should Xel write to you? (chat, reports, the board, pages — not commits, PRs, or tracker text) Multi-select: **Plain and short** / **Detailed, with the reasoning** / **Technical, precise terms** / **Friendly and casual**. English is the base; never offer a specific language (the free-text answer covers one). Each option saves one word, joined with ", " in option order: Plain and short → `plain English`, Detailed → `detailed`, Technical → `technical`, Friendly → `casual`. Free text is added as typed, and a language it names replaces "English". On a re-run, show the current value in the question ("now: `German, technical`") and mark each option whose word is in it as recommended; a part no option covers (a language, the user's own words) is kept unless the user changes it. | the user file has no `language` | current `language`, else **Plain and short** | user file |
| 3 | Which tracker does this project use? Options: **GitHub Issues** / **Jira** / **Linear** / **Pasted text only**. A free-text answer (another tool and how the user works with it) saves `tracker.type=text` and `tracker.description`: one line of at most 200 characters, never a secret. An answer that changes the tracker type replaces the file's whole tracker, so the old tool's fields and description go; the dry run shows the whole tracker before → after. | no `tracker` in the config | the detected one (GitHub Issues with `owner/name` from `origin`, Jira, or Linear when it is the only one found); else pasted text only | project file |
| 4 | Jira: site and project key? Linear: team key (for example `ENG`)? No options: ask it in the reply text (a question card needs two real options) and take the user's next message as the answer; "skip" keeps the current value. Jira needs both parts; see **Row 4** below. | only when the answer to 3 is Jira or Linear | — (typed) | project file |
| 5 | How does your team estimate? Options: **Fibonacci 1–8, Dev and QA** / **One number per ticket, Fibonacci 1–8** / **T-shirt sizes XS–XL, Dev and QA** / **We don't estimate**. The question says that another way (a time unit such as days, or labels of their own) can be typed. See **Row 5** below. | no `estimates` in the config | current `estimates`, else what the tracker shows (**Row 5**), else **Fibonacci 1–8, Dev and QA** | project file |
| 6 | Base branch? | only when detect asked | `main` | project file |
| 7 | Commit message style? (`auto`: the repo's own style, else Conventional Commits; `conventional`; `plain`) | only when detect asked | `auto` | project file |
| 8 | Your projects sit in `<parent folder>` — save it? | the user file has no `projects_dir` | yes | user file |

**Row 4.** Read the answer for each part. Jira: the site is the host only (`your-company.atlassian.net`; drop `https://` and any path). The project key is one the answer names: typed on its own (`ABC`), the part before the dash in a ticket key (`ABC-1` → `ABC`), or the key in a `/browse/ABC-1` or `/projects/ABC` path (as in `/jira/software/projects/ABC/boards/12`). Several keys are fine. A path with no key (`/jira/for-you`) gives none. Linear: the team key is typed on its own (`ENG`) or the part before the dash in an issue key (`ENG-123` → `ENG`). Save them in this shape: `--set tracker.jira.site=your-company.atlassian.net`, `--set 'tracker.jira.projects=["ABC", "VUE"]'` (always a list), `--set tracker.linear.team=ENG`; the write helper refuses a site with a scheme or path and a project key that is not in a list. Only when a part is still missing, ask **once** more for that part only, and show what was understood (for example "Site: `your-company.atlassian.net`. Which project key? For example `ABC`, from a ticket key `ABC-1`"). This follow-up does not count toward the limit of 7. When the second answer still lacks it, save the valid part and name the missing part in the summary.

**Row 5.** Each option saves only the keys that differ from the current value: **Fibonacci 1–8, Dev and QA** → `estimates.who=dev+qa`, `estimates.scale=[1, 2, 3, 5, 8]`; **One number per ticket** → `estimates.who=one` with that scale; **T-shirt sizes** → `estimates.who=dev+qa`, `'estimates.scale=["XS", "S", "M", "L", "XL"]'`; **We don't estimate** → `estimates.who=none`. A typed answer is saved the same way: labels smallest first, or a time unit (`hours`, `days`, `weeks`) with `estimates.split_at`, the size at which Xel recommends a split. A time scale has no top, so when the answer names none, ask **once** more for it in the reply text (this follow-up does not count toward the limit of 7); without an answer, save the unit alone and say in the summary that no split value is set. **What the tracker shows:** when a tracker tool was found (§ 1 step 2) and the tracker is known, read a few recently updated tickets, read-only. Story points or `points:` labels → the Fibonacci option (Dev and QA when a QA points field is filled too, else one number); size labels such as `size:M` → T-shirt sizes. Say in the question what you saw ("tickets in ABC have story points"). Nothing readable or nothing clear → recommend the current value, else the default, and say why in the question ("no tickets read: no tracker tool in this session").

**The cap of 7** counts the main rows: every row of the table except row 4, and any row a later version of setup adds. Row 4 and every follow-up (row 4's one re-ask, row 5's split value for a time unit) sit outside it. Today's table has 7 main rows, so the cap leaves nothing out; the rule is for a longer table. When more than 7 main rows apply, leave rows out in this order until 7 remain:

1. rows detected with certainty: the base branch from git; the commit style when all recent commits agree;
2. the commit style, then the base branch (their defaults still work: `auto`, and the repo's default branch, or `main` with no git);
3. rows whose value a config file already holds.

Never leave out the projects folder. If more than 7 rows still remain, ask them all and say so. The summary lists each row left out with the value Xel will use: "detected, not asked" (step 1), "default, not asked" (step 2), or "kept, not asked" (step 3), each followed by "— tell Raynor to change".

**Never a secret.** When an answer holds a token, password, or key, do not repeat it, do not store it, and offer a `${VAR}` reference instead (for example `${JIRA_TOKEN}`, read from the user's environment at run time). The write helper refuses secret-looking values too.

## 3. Show, then write after a yes

1. For each file, run the write helper with `--dry-run` and the answers that go there. Show the result per file **as text in your reply**, before the write question: the path, each key, and its value before → after. The CLI folds tool output, so a dry run the user did not see in your reply does not count as shown (`gates.md`). Name the private file as "this project only, never committed", the project file as "shared with everyone on the repo — you commit it", and the user file as "all your projects".
2. **Nothing for this project?** When neither the private nor the project file exists and no answer goes to either, add `setup=done` to the private file's dry run. It is shown with the rest and needs the same yes. It ends Raynor's offer in this project, the same way **Continue with defaults** writes `setup=defaults`. On **Cancel** write nothing, so setup is offered again next time.
3. **`AskUserQuestion`:** **Write these (recommended)** / **Change where they go** (for example the title for this project only → the private file) / **Cancel**. No `preview` on any option: the list per file is in your reply text (step 1), and the description of **Write these** names the keys in short (for example "title, language → user file; tracker → project file"), never only a pointer such as "as shown in the tables". Write nothing before the yes.
4. On yes, run the same commands without `--dry-run`. The private file is git-ignored through the clone's exclude file before it is written; add a `.gitignore` line instead only when the user asks for it.
5. Never stage or commit anything. The user commits the project file when they want everyone on the repo to share it.

## 4. Summary

End with a short summary: each file written with its keys (for `setup=done`: "saved so setup is not offered again in this project"); what is still default; the rows the cap left out, with their values (§ 2); the detected facts that need no setting (CONTRIBUTING.md, the PR template, test and lint commands); and any broken file that was skipped. Say that the user can correct any setting later, the user-file ones included, by telling Raynor in plain words.

## Re-run

Running setup again (a user run) is safe: every row shows its current value as the recommended option, only what the user changes is written (§ 2), and keys setup does not know stay in their files.
