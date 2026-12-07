# Playbook: test design (`test-cases.md`)

How Nova turns a ticket's acceptance criteria into testing criteria and test cases (Task A). Nova reads it; Raynor, Tychus, and Horner read the file it produces.

## Inputs

- `brief.md`: the acceptance criteria (AC) and the **Sources** table, with the extracts in `sources/`.
- The approved plan: its **Testing scope**, **E2E scope**, and **Env parity** lines.
- The code the plan touches: read it so the cases follow real branches and contracts.

When a case needs a choice the plan does not cover (an environment, test data, an account, mock or live), do not guess. Write the case with the open point, and stop with `NEEDS-DECISION`: the options and your recommendation. Raynor asks the user (see `gates.md`).

## Output: one file

Write **one** file, `test-cases.md`, in the ticket folder (`<workspace>/xelnaga/<KEY>/`, see `workspace.md`). It has two parts: **testing criteria** (what must be true) and **test cases** (how to prove it). Update the same file when the plan changes; never start a second one.

```markdown
# <KEY> - Test Cases

**Ticket:** <KEY> — <ticket title>
**Plan:** <plan stamp>
**Audience:** Tech and QA

## Coverage
<the AC → cases table>

## Testing Criteria
<numbered criterion groups>

## Definition of Done for Testing
<checklist>

## Test Cases
<one ### block per case>
```

## Coverage table

Put it first, so a reader sees at once that nothing is missing.

| AC | Criteria | Cases | Kinds |
|----|----------|-------|-------|
| AC1 | 1 | TST-EXP-001, TST-EXP-004 | Automated (unit), E2E |
| AC2 | 2, 3 | TST-EXP-002 | Manual (unit-check) |

Every AC has at least one case. An AC that cannot be tested (no environment, no data) still gets a row: write **Not testable — <reason>** and raise it as a question.

## Testing criteria

Criteria say **what must be true**, not how to test it. No steps here.

- Number the groups: `### 1. <Group name>`. Name each group by observable behavior ("Export Filename", "Error On Empty Report").
- Each rule has a **Pass** and a **Fail** condition a tester can observe. One line of context under a group only when it explains why the rule exists.
- Use a table when a group has several rules; bold **Pass:** / **Fail:** lines when it has one.
- Use a three-column table (Order, When this applies, Required behavior) when the order of rules matters.
- No file paths or code detail.

```markdown
### 1. <Group Name>

| Requirement | Pass | Fail |
|-------------|------|------|
| **<Short label>** | <observable pass condition> | <observable fail condition> |

### 2. <Group Name>

**Pass:** <observable condition>
**Fail:** <observable condition>
```

### Definition of Done for Testing

A numbered checklist with one line per criterion group, then the acceptance sentence:

```markdown
1. <Group 1 theme> confirmed
2. <Group 2 theme> confirmed

<KEY> is accepted when Tech and QA confirm these behaviors on representative flows.
```

When the ticket is about natural-language output (an assistant reply, a generated text), add once: "No exact phrase is required; **semantic equivalence** passes."

## Test cases

Each case is one `###` block. Separate cases with `---` (none before the first or after the last).

- **Code:** `TST-<AREA>-<NNN>`. Pick one short area per ticket (`EXP`, `AUTH`, `API`, `BUG`, `REG`). Number `001`, `002`, … in run order: core paths first, edge and failure cases later. Codes are unique in the file and never reused for a different case.
- **Title:** short, in Title Case.
- **Kind:** exactly one of the three below.

| Kind | Meaning | Who runs it, how |
|------|---------|------------------|
| **Automated (unit)** | A unit or integration test in the project's test suite | Nova runs the suite each loop; name the test when it exists, or say "to be written by Tychus" |
| **Manual (unit-check)** | One class, function, or module checked by hand in the local environment | Nova, per `unit-check.md` |
| **E2E** | A user-level flow through the running system | The `e2e` hook only (`config.md`); reported per `test-report.md` |

E2E cases exist only when the plan has E2E scope. When the `e2e` hook is not set, still write the E2E cases the AC needs; their result is "Skipped — no `e2e` hook".

```markdown
### TST-<AREA>-<NNN> — <Short Title>

- **Kind:** Automated (unit) | Manual (unit-check) | E2E
- **Goal:** <what this proves; name the AC and criteria, e.g. "AC2, criteria 2, 3">
- **Setup / Prerequisites:**
  - **Environment:** <local, or an environment name from the config>
  - **Existing data:** <records, flags, an earlier TST-* that must pass first, or none>
  - **Role / access:** <which user or API identity; no secrets>
  - **Dependent work:** <another ticket, a feature flag, seed data, or none>
- **Steps:**
  - <one action>
  - <one action>
- **Expected result:**
  - <measurable pass condition>
- **Evidence to collect:**
  - <IDs, log lines, API status and body fields, screenshots, test output>
```

### Rules for each case

- **Setup** passes this test: another person can tell whether the case is fair to run and to judge. Write `none` only when a bucket is really empty.
- **Steps:** short bullets, one action each. For a conversation flow, quote the user's message in the step.
- **Expected result** is measurable. Never "works correctly".
- **Evidence** is practical: what you will copy into the loop report.
- No passwords, tokens, or env values anywhere.

## How many cases

1. Read every criterion group.
2. Give each critical group at least one case; one case may cover related groups.
3. Add **positive** paths and the **boundary** paths that matter: invalid input, missing data, errors, permissions.
4. When behavior may spread across several steps or messages, let the case use several steps; do not demand everything in the first one.
5. Drop cases that differ only in wording. A focused change usually needs 6–12 cases; a narrow one fewer.

## Check before you report

- [ ] Every AC is in the coverage table with at least one case, or marked **Not testable** with a question raised.
- [ ] Every case has a unique code, a kind, and all fields with bold labels.
- [ ] Criteria have no steps; cases do not repeat the criteria text.
- [ ] E2E cases match the plan's E2E scope.
- [ ] No secrets, real customer data, or internal hosts.

Then add the `Test design · <date, time>` section to the Test Report (Nova) page (AC → cases), and report `DONE`. Disagreement with the plan's test or E2E scope goes under **Suggestions**, not into the file.
