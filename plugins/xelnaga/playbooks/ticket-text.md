# Playbook: ticket text

The standard for text about a ticket: what a good ticket contains and avoids, the acceptance criteria (AC) block, the stakeholder Summary block, and document titles. Horner uses it for `brief.md` and proposed AC. Everyone who writes text that leaves the team (a tracker comment, a PR, a page for the product owner or QA) follows it too; that text never names the team or its members and never uses a team "we" (team.md § Outside the team, no team names).

## Ticket shape

### Core parts (every ticket)

| Part | Good when |
|------|-----------|
| **Title** | Names the outcome; specific; about 80 characters or less |
| **Problem / goal** | What is wrong or wanted, for whom, and why it matters, in 1–3 sentences a newcomer understands |
| **Scope** | What changes (behaviour, rules, decisions), with explicit **in** and **out of scope** |
| **Acceptance criteria** | Testable, in the [AC block](#acceptance-criteria-block). Behaviour changes get concrete examples with the expected result |
| **References** | Links to docs, related tickets, PRs, reports, not copies |
| **Metadata** | Type, priority, owner, parent, estimate: set, or knowingly left empty |

A bug also gives the steps to reproduce, the expected and the actual result, and where it happens.

### Only when relevant

- **Current state** once work has started: done, verified, left, with PR links.
- **Decisions:** who decided what and when; mark withdrawn decisions so nobody adds them again.
- **Risks and rollout:** migration, backfill, config or env change, dependencies, rollback.
- **Impact:** one line of numbers plus a link to the full analysis.
- **Open questions:** unresolved decisions, each with an owner.

### Code in a ticket

The ticket owns the **what** and **why**; the plan and the PR own the **how**. Code detail belongs in a ticket only as:

- a **root-cause pointer** after an investigation;
- **constraints**: hard limits, each with a reason;
- a **suggested approach (not binding)**, labelled as such;
- review feedback while work is in progress;
- the content of a technical-by-nature task, where the how is the what.

Avoid: a solution stated as a requirement with no reason; references by line number only (`orders_service.py:601`; write `orders_service.py` → `export_report()`, or a permalink pinned to a commit); copied code; a full design.

### Should not contain

- Repeated boilerplate, disclaimers, process or self commentary, prioritisation essays.
- Old numbers that later numbers replaced; keep the current figure.
- Raw logs, queries, or long outputs; link them or keep a one-line summary.
- Facts that contradict each other or are out of date.

### Principles

1. **One source of truth.** The description holds the current state; comments hold history. When a comment changes the scope, update the description.
2. **Every sentence earns its place:** it helps someone build, test, or decide.
3. **Link, don't copy.**
4. **Right-size.** A small bug needs a few lines; an epic needs structure.
5. **Nothing actionable is lost** when a ticket is rewritten or shortened: every fact, decision, caveat, and code pointer is kept, merged, linked, or dropped with a reason.

## Acceptance criteria block

```markdown
## <KEY> — Acceptance criteria

### Scope

One short paragraph: what behaviour or surface this work covers, who it affects, and any boundary.

---

### Functional

1. **<short name>** — Testable outcome in plain language.

---

### Non-functional / quality

1. **<short name>** — Only what matters for this task (performance, logging, security, consistency with docs).

---

### Out of scope

- **<short name>** — What this ticket does not change or deliver.
```

- Use the real key in the heading; with no key, write `## Acceptance criteria`.
- Keep **Scope**, **Functional**, and **Out of scope**. Drop **Non-functional** when nothing applies; add a section (Security, Accessibility, Rollback) when the task needs it.
- **Testable and concise:** one idea per item, each checked by a review, a QA step, or an automated test. Never "should work well".
- **No channel assumptions:** do not name a channel or medium (email, SMS, mobile app) unless the ticket is about it.
- **Proposed AC:** keep the ticket's own AC as written. When they are missing or weak, add new items marked `(proposed)` so the user confirms them at gate 1.
- **Thin context:** infer scope from the title, the branch, and linked PRs; state the assumptions under **Scope**.

## Summary block (stakeholder documents)

For a review or handoff document for people outside the team (a product owner, operations, another team). Not a chat message, and not a replacement for the AC block.

```markdown
## Summary

This document summarizes the <what> changes regarding <topic>, and what to look for when reviewing them.

**Work item:** [PROJ-123](<tracker link>)

### Problems

- …

### Improvements

- …
```

- **Intro:** one to three short sentences: what the document summarizes and, if useful, what feedback is wanted. Neutral, third-person voice: no greetings, no direct address, no boilerplate.
- **Work item:** a link from `tracker.md` § Links on pages, after the intro and before **Problems**. A `NO-TICKET-…` key is plain text.
- **Problems / Improvements:** short bullets for a domain reader. No file paths, commit hashes, or internal code names unless asked.

## Document titles

When one document holds several blocks (Summary, AC, other sections):

- Give it **one short title** (a single `#` line, or the page title): the key, an em dash, a short plain topic. Example: `PROJ-123 — Export timeout on large reports`. No file paths, hashes, or long subtitles.
- `## Summary` and `## <KEY> — Acceptance criteria` are sections, not the title. Default order: **Summary**, then **Acceptance criteria**, then the rest.
- A document with only one block needs no separate title unless it is a named page or file.
