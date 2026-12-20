# Playbook: estimate a ticket

How Horner sizes a ticket on the project's own scale, right after the brief and before Raynor plans. Horner writes `estimate.md` only; Raynor writes the approved values to the tracker after gate 1 (`tracker.md`).

**The estimate settings** come from the resolved config (`config.md`, `estimates`):

- **`who`** — `dev+qa` (default): **Dev** and **QA** are scored separately. `one`: one **Estimate** for the whole ticket (the build and its checking together), with one confidence. `none`: no estimate at all — skip this playbook, write no `estimate.md`, and put "off (config)" under **Estimation** in `brief.md`.
- **`scale`** — the values an estimate takes: numbers (default `1 2 3 5 8`), labels smallest first (for example `XS S M L XL`), or a time unit (`hours`, `days`, `weeks`) for an amount.
- **`split_at`** — the size at which you recommend a split; unset means the top of the scale. A time scale has no top: when `split_at` is unset there, recommend a split by judgment and say that no split value is set.

Below, "the low end", "the middle", and "the top" mean positions on the configured scale; the numbers in brackets are the default scale.

## 1. Which audiences need an estimate

With `who` = `one`, the one audience is **Estimate**: it counts as already estimated when the Dev column below says so. With `dev+qa`: Dev and QA are two separate capacity buckets, never one sum. QA points cover QA work only (cases, runs, retests, report), not the implementation. Estimate **only the missing audiences**; never re-estimate or overwrite an existing estimate.

| Tracker | Dev already estimated when | QA already estimated when |
|---------|----------------------------|---------------------------|
| Jira | `fields.story_points` has a value, or the `estimate_labels.dev` label is on the ticket | `fields.qa_story_points` has a value, or the `estimate_labels.qa` label is on the ticket |
| GitHub Issues | a label starts with `labels.estimate_prefix` (`points:3`) | never stored; estimate it, it stays in `estimate.md` |
| Linear | the estimate the connector returns | not shown by the connector; estimate it |
| Pasted text | never stored; estimate it | never stored; estimate it |

**An estimate comment counts too**, on any tracker: a comment whose first line starts with `Estimate:` (the form § 6 writes for a label or time value) marks the audiences it names as estimated — `Estimate: Dev M · QA S` both, a bare `Estimate: M` the Dev or the one estimate.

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

- Mostly S → the low end of the scale; mixed M → the middle; any L → the top (default scale: `1`–`2` / `3`–`5` / `8`).
- **Scale:** only values on `estimates.scale`, relative size (a `3` means "about like other 3s"); hours or days only when the scale is a time unit.
- **At or above `split_at`:** write the honest value and recommend a split. Write the top of the scale only when the honest size is beyond it; on a time scale, write the honest amount. On the default scale (split at the top, `8`) this is the old rule: "above 8, write 8 and recommend a split".
- **Mostly investigation:** the estimate is in the low half of the scale (the ticket as written); recommend a spike and say what it must answer.
- **Never** write "split" or "spike" as the estimate. **Never** change the number because of confidence.
- AI makes typing cheap; review, verification, unknowns, and product back-and-forth still count.
- **QA is scored on its own**, from QA inputs, before you compare it with Dev. When the result depends on output that changes between runs (for example LLM output), count the repeated runs under Effort.

QA sanity check for the default scale; other scales map by position (the drivers set the size; this only checks it):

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

- **Estimate at or above `split_at`** → split into named slices with a size each.
- **Confidence 0–2** → refine first: turn each gap that moves the number into an open question (`refine.md` § open questions) and tell Raynor the number is not yet a firm size to plan with. Recommend a spike when the gap is a technical unknown.

## 6. Write `estimate.md`

Team report format; this content under **Details**. Omit the lines of an audience you did not estimate, and **QA vs Dev** unless both were estimated. With `who` = `one`, write a single **Estimate** line (and one **Why this number**) instead of the Dev and QA lines. Write the value as the scale gives it: `3`, `M`, or `2 days`. Write `none seen` for an empty bucket; never invent repos, blockers, or dependencies. Add a one-line result to **Estimation** in `brief.md`.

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

Fill only the row of the configured tracker, with the real field and label names from the config. With `who` = `one`, the value goes where the Dev value goes. **A label or time value** (`M`, `2 days`) never goes into a numeric field or a points label: propose it as a **tracker comment** instead. Its first line is fixed, so a later run finds it (§ 1): `Estimate: M`, `Estimate: 5 days`, or `Estimate: Dev M · QA S` — the values only, no confidence and no team name. Still add the `estimate_labels` that mark the ticket as estimated. Skip a write whose field or label is empty and say so. Labels are **added only**; never remove other labels. A confidence of 0–2 is noted here and in the report, never on the ticket.

## Status

`DONE` when `estimate.md` is written, even at low confidence. Never `BLOCKED` for a vague ticket: give the number and the gaps.
