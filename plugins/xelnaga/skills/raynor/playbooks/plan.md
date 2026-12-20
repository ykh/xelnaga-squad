# Playbook: the implementation plan

How Raynor prepares and writes the plan for a ticket. Read by Raynor only, at workflow step 3. Raynor's SKILL.md (§ "3. Plan (you) — gate 1") holds the choices table, gate 1, and the Plan page; this file holds the work before the plan, the plan file, and its content.

## Before you write

Work through these in order. Skip what the user or the brief already settled.

1. **Ticket context.** Use `brief.md` (its **Sources** table and the extracts in `sources/`) and the answers in `actions.md`. Read the code read-only. Use `gh` only when the ticket links PRs or branches you need. Check the repo for docs on the ticket (`docs/<KEY>/`, design notes, test docs named in the ticket). Do not refine the ticket again: a gap in the AC goes back to Horner (`ticket-text.md`).
2. **Solution approach.** One of **Minimal and efficient** (smallest correct change, no drive-by refactors), **Thorough / production-grade** (deeper fix, broader hardening), **Quick fix** (fast patch, limited root-cause work), or the user's own bar. Thorough with an unclear design → the first sub-task is a short design note, approved before code.
3. **Guardrails.** Always in the plan:
   - No side effects: do not change unrelated code paths.
   - No regressions: keep behaviour outside the fix scope.
   - No unrelated flow breaks, unless the ticket asks to fix them.
   - No over-engineering: no early abstractions, no "while we're here" refactors.
4. **E2E scope.** One of **E2E in this plan**, **E2E later**, **Not needed** (say why, for example docs-only), **No E2E in this plan**. Offer **E2E in this plan** only when `hooks.e2e` is set (`config.md`). Not set → the plan says "E2E skipped — no `e2e` hook in the config" under **Out of scope**. With E2E in the plan, the testing steps point to Nova's playbooks (`test-design.md`, `test-report.md`, `unit-check.md`); never copy a runbook into the plan.
5. **Python todos.** When the plan changes Python code or the repo has Ruff set up (`pyproject.toml`, `ruff.toml`, a Makefile target, pre-commit):
   - **Ruff** (default yes): a todo to run `ruff format` and `ruff check` on the changed Python files and fix the findings before the PR. Use the repo's usual command (`ruff`, `uv run ruff`, `make lint`).
   - **Code docs** (default yes, when the plan adds or changes modules, classes, functions, or methods, public and private alike): a todo to document them while implementing, in the same PR (`code-docs.md`).
6. **Engineering bar.** When the plan changes code: a todo "Follow `engineering.md` while implementing". Do not paste its text into the plan.
7. **Branch.** Name it per `git.md`. Do not check out anything while planning.
8. **Unreleased work.** After the first draft, run `unreleased-risks.md` and add its section to the plan.

The choices in steps 2, 4, and 5 go into the gate 1 batch with the others in SKILL.md.

## The plan file

- Path: `~/.claude/plans/xelnaga-<key>.md`. With several plans (for example one per repository): `~/.claude/plans/xelnaga-<key>-<part>.md`, each with its own stamp.
- Not in the workspace folder and not in the repo, unless the user asks for a committed plan doc.
- **No plan mode.** Never use plan mode or `ExitPlanMode`. Raynor writes the file, publishes the Plan page, and asks for approval with `AskUserQuestion` (gate 1).
- Plain Markdown, no YAML front matter. The plan file is the source of truth for the Plan page.

## Content

### Always (both styles)

- **Title** with the key and the stamp: `# <Plan title> (<KEY>) <stamp>`.
- **Overview:** one paragraph under the title: the outcome and the key design choices.
- **`## Goals`:** outcomes only, a bullet list, no implementation detail.
- **The choices:** solution approach, guardrails, testing scope, and the lines members read: **Env parity**, **Eval**, **Access** (when the plan has them), Ruff and code docs (when chosen). Structured style puts them under `## Constraints`; Flexible style puts them where they fit.
- **`## Todos`:** a checklist (`- [ ] <one-line task>`), with the Ruff, code-docs, and engineering-bar todos when they apply.
- **`## Risks`:** ticket risks, sources or repos accepted as gaps, and one **assumption** per open question that does not block the plan (see below).
- **`## Out of scope for this milestone`:** explicit non-goals, including deferred or skipped E2E and any todo the user declined.
- **`## Change log`:** one line per stamp, newest first (see below).

### Flexible style

Raynor picks the other sections and their depth from the ticket, the repo, and the choices. Numbered steps are fine; `### P0` sub-tasks are not required.

### Structured style — section order

1. `# <Plan title> (<KEY>) <stamp>` and the overview paragraph.
2. `## Acronyms and terms` — every project term used below.
3. `## Goals`.
4. `## Product perspective` — for the product owner, in plain words. Start with `### Summary` (one short paragraph), then bullets: the solution, how it solves the problem, the product outcome. A small diagram when it is clearer than text.
5. `## Constraints` — solution approach, guardrails, testing scope, env parity, eval, access, Ruff, code docs, engineering bar.
6. `## Current code and dependencies` — the code paths and outside services the change builds on.
7. `## Where it lands` — entry points and consumers in the target code.
8. `## Data flow` — optional.
9. `### Runtime sequence` — optional; when the order of steps at run time matters.
10. `### Request and response schemas` — optional; code blocks for models and schemas.
11. `## Testing` — when E2E is in the plan, or tests are a real part of the work: what proves each AC, with links to Nova's playbooks.
12. `## Sub-tasks (run in order)` — `### P0`, `### P1`, … each with its scope and links to the files. Code-docs work sits next to the code it documents; the Ruff step comes last, before the PR.
13. `## Todos`.
14. `## Risks`.
15. `## Unreleased work risks` — from `unreleased-risks.md`.
16. `## Open questions` — numbered; unresolved decisions and follow-ups.
17. `## Out of scope for this milestone`.
18. `## Change log`.

Sections 8–10 only when they help. Keep the order of the ones you include.

### Open questions and assumptions

Every question found while planning goes into `actions.md` (stage **Planning**) at once; it is never settled silently in the plan. Questions that block the plan stop gate 1 (SKILL.md § action gate). For each one that does not block, write an assumption under `## Risks`:

```markdown
- **Assumption (Q4):** <the recommended answer the plan builds on>. If wrong: <what changes>.
```

When the answer comes, update the plan (minor bump) and remove or confirm the assumption.

## Version stamp

Format: `<major>.<minor>-<yyyymmdd>-<hhMM>`, at the end of the H1 title. Example: `1.3-20261030-1238`.

- **First stamp:** `1.0` with the current date and time.
- **Every edit bumps the stamp before saving**, and the date and time become the save moment.
- **Minor** (`1.3` → `1.4`): wording, links, format, content added or removed, a sub-task refined, an assumption confirmed, the unreleased-risks section added — anything that keeps the architecture and scope.
- **Major** (`1.4` → `2.0`): an architecture change, a scope change, a contract or schema break, a section removed or given a new purpose.
- Show the stamp exactly as written on every page and in `board.md`; never shorten it to "v1.4".

## Change log

One line per stamp, newest first, at the end of the plan:

```markdown
- 1.4-20261031-0915 — Added retry on export timeout (Q4 answered) — <title>
- 1.3-20261030-1238 — Added unreleased work risks — Raynor
- 1.0-20261030-1105 — First plan — Raynor
```

"Decided by" is the user's title (**<title>**) for the user's decisions and **Raynor** for Raynor's own.

## Diagrams

Use Mermaid only when it is clearer than text. Keep identifiers simple (no slashes, dots, or colons in aliases). Avoid parentheses, equals signs, and braces in labels. Skip the `%%{init}%%` directive.

## Style

Plain English, short sentences. Link file paths as Markdown links. Say what changes for users and why. Keep the plan to this milestone; push the rest to **Open questions** or **Out of scope**.
