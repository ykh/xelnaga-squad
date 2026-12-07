# Playbook: refine a ticket into a brief

How Horner turns a ticket (tracker issue or pasted text) into a clear `brief.md`: the task type, the sources, a vagueness check, proposed acceptance criteria, and open questions. Horner never asks the user: every gap becomes an open question in `brief.md`, and Raynor takes it to the user.

A good brief answers: **what**, **why**, **for whom**, and **how we know it is done**. Right-size the work: a typo fix needs two lines; an epic needs scope and a breakdown.

## 1. Recognise the task type

Take the type from the tracker (`tracker.md`). When it is missing, or the text reads like another type, say so in the brief with one line of reason ("Reads like a Bug: it describes broken behaviour"). Do not change the ticket; the user decides at gate 1.

| Type | Use when | The brief must have |
|------|----------|---------------------|
| **Bug** | Something is broken compared with expected behaviour | Steps to reproduce, expected vs actual, environment, evidence (logs, IDs, screenshots); an AC that repeats the steps and expects the fix |
| **Story** | A user-facing capability or improvement | Persona, goal, benefit ("As a …, I want …, so that …"); a success signal when one is known |
| **Task** | A concrete unit of work, often technical | The goal and why it is needed |
| **Epic** | A large effort over several stories or tasks | Scope in and out; a proposed breakdown into child items |
| **Spike** | Time-boxed research to reduce unknowns | The question to answer, the time-box, the expected output (decision, doc, recommendation) |

An Epic is too big for one team run: say so as an open question and propose the first child item to take.

## 2. Check every source (source access gate)

Read each source the ticket points to (description, comments, attachments, linked issues, docs, designs, PRs, repositories) with the fitting tool. Save a short extract in `sources/<n>-<slug>.md` (no secrets, tokens, or personal data).

When a source **cannot be read**:

1. Name the source.
2. Say **why** (no access, login needed, connector not authorised, broken link, no local clone, private repo).
3. Say **who needs it** (Horner, Tychus, Nova, Zeratul, or all) and what it could change.
4. **Never guess its content.** Mark it `readable: no` in the **Sources** table.
5. When it blocks the plan, add an open question ("Share access to <source>") and end with `NEEDS-DECISION`.

## 3. Vagueness check

Read the ticket and the extracts as a newcomer would. Flag each problem in the brief and propose a concrete fix; never fix it silently.

| Flag | Example | Proposed fix |
|------|---------|--------------|
| **Vague terms** | "make it faster", "fix the flow" | Faster than what, measured where? Which flow, which step? |
| **Missing who / why** | No persona, no problem statement | Name the user or system affected and the problem it causes |
| **Untestable outcome** | "should work well", "better UX" | Rewrite as a check someone can pass or fail |
| **Contradiction** | Description and AC disagree; a comment reverses the description | Quote both; recommend one; ask who decides |
| **Scope creep** | "also refactor X", "while we are there" | Propose a boundary; move the extra under **Out of scope** or a follow-up |

When the context is thin, or the work spans several teams, say so plainly in the brief instead of filling the gap. Keep the gaps visible as open questions.

## 4. Acceptance criteria

Use the AC block from `ticket-text.md` (**Scope**, **Functional**, **Non-functional** only when needed, **Out of scope**).

- Keep the ticket's own AC word for word. Number them as they are.
- When AC are missing or weak, add **proposed** AC and mark each one `(proposed)` at the end of the line. The user confirms or drops them at gate 1.
- Each AC is one testable outcome in plain language. No implementation detail unless the ticket asks for it.
- Out of scope lists what this ticket does **not** deliver; it is where scope creep from step 3 goes.

```markdown
### Functional
1. **Export finishes** — A CSV export of 10,000 orders completes without a timeout.
2. **Empty result** — An export with no matching orders returns a file with headers only. (proposed)
```

## 5. Open questions

Number them `Q1`, `Q2`, … in `brief.md` under **Open questions**. Raynor copies them into `actions.md`. Each one has:

| Part | Rule |
|------|------|
| **Question** | ≤ 25 words, one decision per question |
| **Recommendation** | ≤ 15 words: your proposed answer |
| **Who answers** | The user, the product owner (from the tracker, `tracker.md`), the QA lead, or another team |
| **Blocks** | What cannot start or be decided without it (the plan, an AC, an estimate, nothing) |
| **Context** | One or two lines: where the question comes from and why it matters |

```markdown
**Q1.** Should an export with no matching orders return an empty file or an error?
- Recommendation: Empty file with headers only.
- Who answers: the product owner
- Blocks: AC 2 and Nova's test design
- Context: The ticket says "handle empty exports"; the current code throws a 500.
```

Ask only what changes the work. A question whose answer does not change scope, AC, or the estimate is a note, not a question. Anything a person must share or check (an access, a document) goes under **Sources** too, so Raynor adds it as an action.

## Status

`DONE` when the brief is complete, even with open questions that do not block the plan. `NEEDS-DECISION` when an open question or an unreadable source blocks the plan; name which ones.
