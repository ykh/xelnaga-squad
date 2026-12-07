# Playbook: estimate a ticket

How Horner sizes a ticket in story points for the **Dev** and **QA** audiences, right after the brief and before Raynor plans. Horner writes `estimate.md` only; Raynor writes the approved values to the tracker after gate 1 (`tracker.md`).

## 1. Which audiences need an estimate

Dev and QA are two separate capacity buckets, never one sum. QA points cover QA work only (cases, runs, retests, report), not the implementation. Estimate **only the missing audiences**; never re-estimate or overwrite an existing estimate.

| Tracker | Dev already estimated when | QA already estimated when |
|---------|----------------------------|---------------------------|
| Jira | `fields.story_points` has a value, or the `estimate_labels.dev` label is on the ticket | `fields.qa_story_points` has a value, or the `estimate_labels.qa` label is on the ticket |
| GitHub Issues | a label starts with `labels.estimate_prefix` (`points:3`) | never stored; estimate it, it stays in `estimate.md` |
| Pasted text | never stored; estimate it | never stored; estimate it |

A configured field or label that the ticket does not have, or one that is not configured: you cannot tell, so treat the audience as missing and say so in `estimate.md`. Write the existing values in the **Estimation** section of `brief.md`.

## 2. Gather (read-only, time-boxed)

Enough context to pick a number, not a workshop. Use `brief.md`, the extracts in `sources/`, and:

- **Links:** keep apart a link that **blocks the start** (blocked by) and a link that **must ship together** (needed in the same release). The first is a blocker; the second is a dependency and a QA risk.
- **Dev:** glance at the related code in every repo the brief names: entry points, similar existing code, the obvious blast radius. One combined Dev number, even over several repos.
- **QA:** AC, existing test docs, the surfaces touched, environments, test data. Use code only to judge the blast radius.

**Unreadable source** that could change a number: name it, why, and which audience it affects (as in `refine.md` § source access gate). Do not stop: lower that audience's confidence, list the source under **Gaps**, and never guess its content. Skip sources that would not change the number.

## 3. Score four factors

Rate each factor **S / M / L** in your head, then combine with judgment (a guide, not a formula).

| Factor | Dev meaning | QA meaning |
|--------|-------------|------------|
| **Complexity** | New design vs a known pattern; not lines of code | How hard it is to know pass / fail: scenarios, roles, data combinations, multi-step flows |
| **Effort** | Remaining human work: glue, tests, review, the developer's own verification | Surfaces (UI, API, notifications, jobs, integrations), environments, test data, cases, runs, retests, evidence, report; existing automation lowers it |
| **Risk** | Production, data, rollback | Cost of a missed fail; the regression area; other unreleased work in the same test environment; must-ship-together links |
| **Unknowns** | A spike or a decision is needed first | No clear pass/fail oracle, no environment, unclear test data, thin AC |

- Mostly S → `1` or `2`. Mixed M → `3` or `5`. Any L → `8`.
- **Scale:** `1 2 3 5 8` only, relative size, never hours. A `3` means "about like other 3s".
- **Above 8:** the estimate is `8` and you recommend a split.
- **Mostly investigation:** the estimate is `1`–`3` (the ticket as written); recommend a spike and say what it must answer.
- **Never** write "split" or "spike" as the estimate. **Never** change the number because of confidence.
- AI makes typing cheap; review, verification, unknowns, and product back-and-forth still count.
- **QA is scored on its own**, from QA inputs, before you compare it with Dev. When the result depends on output that changes between runs (for example LLM output), count the repeated runs under Effort.

QA sanity check (the drivers set the size; this only checks it):

| QA | Typical shape |
|----|---------------|
| `1` | One surface, a few cases, existing environment and data, clear pass/fail |
| `2` | One surface, some cases, light setup |
| `3` | Several scenarios or two surfaces, some data setup, one retest round likely |
| `5` | Multi-step or non-deterministic flows, several environments or roles, real setup work |
| `8` | Many surfaces or environments, high risk, wide regression — recommend a split |

## 4. Confidence 0–5

Every estimate gets a number **and** a confidence, per audience. A vague ticket still gets a best-effort number.

| Score | Meaning |
|-------|---------|
| 5 | Refined: solid AC, enough context, code checked, few gaps |
| 4 | Mostly clear; minor gaps unlikely to move the number |
| 3 | Usable; some vagueness or an unchecked repo; it might move |
| 2 | Significant gaps (thin AC, open product decision, skipped repo); the number is directional |
| 1 | Very vague; best effort only |
| 0 | Almost no usable context; a placeholder |

Raise it for clear AC, decisive recent comments, links read, code seen, a similar done ticket. Lower it for thin or contradictory AC, unknown blast radius, an unread repo or source, hidden scope, or when you cannot choose between two steps. Each gap should explain a lower score.

## 5. Recommendations

Add them beside the number, never instead of it:

- **Estimate 8** → split into named slices with a size each.
- **Confidence 0–2** → refine first: turn each gap that moves the number into an open question (`refine.md` § open questions) and tell Raynor the number is not a sure sprint load. Recommend a spike when the gap is a technical unknown.

## 6. Write `estimate.md`

Team report format; this content under **Details**. Omit the lines of an audience you did not estimate, and **QA vs Dev** unless both were estimated. Write `none seen` for an empty bucket; never invent repos, blockers, or dependencies. Add a one-line result to **Estimation** in `brief.md`.

```markdown
- **Ticket:** PROJ-123 — <title>
- **Dev estimate:** 3 · **confidence** 2/5 · factors: complexity M · effort M · risk S · unknowns M
- **QA estimate:** 5 · **confidence** 3/5 · factors: complexity M · effort M · risk M · unknowns S
- **QA vs Dev:** higher — two roles and repeated runs cost more than the code change
- **Status:** proposed (Raynor writes it after gate 1)

### Recommendations            (omit when none)
### Confidence drivers         — What we had / Gaps (short bullets)
### Checked                    — Repos (opened or skipped, and why) · Ticket parts used · Blockers · Dependencies
### Why this Dev number        — 3–5 bullets: what is known, what costs time, "not a 2 because …", "not a 5 because …"
### Why this QA number         — 3–5 bullets citing QA drivers (scenarios, surfaces, setup, retests, risk), not code

### Proposed tracker write
| Tracker | Write |
|---------|-------|
| Jira | `<fields.story_points>` = 3, `<fields.qa_story_points>` = 5; add labels `<estimate_labels.dev>`, `<estimate_labels.qa>` |
| GitHub Issues | add label `<estimate_prefix>3` (Dev only) |
| Pasted text | not written; this file is the record |
```

Fill only the row of the configured tracker, with the real field and label names from the config. Skip a write whose field or label is empty and say so. Labels are **added only**; never remove other labels. A confidence of 0–2 is noted here and in the report, never on the ticket.

## Status

`DONE` when `estimate.md` is written, even at low confidence. Never `BLOCKED` for a vague ticket: give the number and the gaps.
