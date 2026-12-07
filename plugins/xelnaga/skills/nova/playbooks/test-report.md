# Playbook: test reports

How Nova writes the two test reports: the detailed **E2E run report** (internal, in the ticket folder) and the short **QA report** (`nova-deploy-qa.md`) that goes to the tracker after a deploy. Nova reads it; Raynor reads it to check the QA report before the tracker write.

## Where E2E runs come from

E2E runs come **only** from the `e2e` hook in the config (`config.md`): a command with `{env}` (`local` for local runs, or the deployed environment) and `{cases}` (a file with the case IDs to run), or a skill.

- **Hook not set:** do not run E2E. Write "Skipped — no `e2e` hook in the config" in the loop report, on the Test Report (Nova) page, and as the result of every E2E case. Never write your own E2E script.
- **Hook failed:** report the command and the error (secrets masked) and stop with `BLOCKED`. Run it once; never retry in a loop.
- Run only the E2E cases from `test-cases.md` that the plan or Raynor names. Put their IDs in the `{cases}` file.

## Formatting rules (both reports)

- A `label: value` line always has a bold label: `- **Label:** value`. Values stay plain.
- No unlabeled continuation lines under a field.
- A value that contains Markdown (a `#` heading, `**bold**`, a list) goes in a fenced `text` block right after its label, so it cannot break the report outline: `- **Content (verbatim, fenced):**`, a blank line, then the block. Wrap only that value.
- No raw JSON: flatten it into `label: value` bullets.
- A value you did not verify is written `(not verified)`.
- Never a token, password, or env value. Mask secrets in commands and output.

## 1. E2E run report (internal)

**File:** `e2e-L<n>-<env>.md` in the ticket folder for a loop run, `e2e-deploy<n>-<env>.md` for a deploy check. Never overwrite a report; a second run in the same loop adds `-r2`. Link it from your loop report.

```markdown
# E2E Report - <KEY> - <YYYYMMDD-HHMM> - <scenario>

## Metadata
- **Date and time:** <local time when the run finished>
- **Environment:** <local, or the environment name>
- **Hook:** <the e2e command or skill, secrets masked>
- **Build:** <commit or image tag>
- **Env parity:** <key names: same as local / differs>

## Related documents
- **Test cases:** [test-cases.md](test-cases.md)
- **Loop report:** [nova-L<n>.md](nova-L<n>.md)

## Goal and scope
- **Goal:** <one line>
- **In scope:** <case IDs>
- **Out of scope:** <what was not run, and why>

## What was executed
1. <step actually run>
- **Skipped:** <step — reason>

## Verification evidence
- <API / UI / log / database proof lines, with status codes>

## Key identifiers
- <every ID the run created or used: records, messages, conversations, jobs>

## Results
- **<Case ID>:** <expected> → <observed> — Pass | Fail | Partial

## Issues and next actions
- <issue — blocks the goal: yes / no — next action>

## Final outcome
- **Status:** Pass | Fail | Partial
- **Conclusion:** <one sentence>

## Summary
<one #### block per case, below>
```

**Summary block per case:**

```markdown
#### TST-<AREA>-<NNN> — <Title>

- **Environment:** <environment>
- **Setup / Prerequisites:**
  - **Environment:** <same or more specific>
  - **Existing data:** <records or an earlier TST-*, or none>
  - **Role / access:** <identity; no secrets>
  - **Dependent work:** <ticket, flag, seed, or none>
- **Result:** Pass | Fail | Not run
- <transcript or evidence, below>
```

**Transcript or evidence** (for flows with messages, events, or API calls):

- One block per message or call, oldest first, `---` between blocks.
- First line groups the IDs: `- **Message ID:** 2640 | **Role:** assistant | **Conversation:** 295 | **Time:** 19 May 2026 16:30:24`.
- Then one bullet per field, values verbatim and never cut. Group short related fields on one line with `|`.
- **Images:** one HTTPS URL per nested bullet, after the content. Omit the field when there are none.

## 2. QA report (`nova-deploy-qa.md`)

The short report for the QA team and the ticket's owner, written after a deploy check. It mirrors **every** case in `test-cases.md`, in the same order, with its result on the deployed environment.

**Format:** headings, bullets, and bold labels only. **No tables**, so it can also be typed into a tracker's editor.

```markdown
**Post-deployment — <environment> — <date>**

QA report page: <link>

- **Environment:** <environment name from the config>
- **Build:** <version or tag, when it means something to QA>
- **Overall:** Pass | Fail | Partial
- **Counts:** <n> passed · <n> failed · <n> not run
- **Services:** <all healthy, or the service and the problem in plain words>
- **Cases covered:**
  - **TST-<AREA>-001 — <Title>:** Pass
  - **TST-<AREA>-002 — <Title>:** Not run

### TST-<AREA>-001 — <Title>

- **Goal:** <one line from test-cases.md>
- **Setup / Prerequisites:** <one line: environment, data, role; or none>
- **Result:** Pass | Fail | Not run
- **Expected vs observed:** <one line>
- **Test data:** <IDs created on the environment, or none>
```

Raynor fills in the page link. Use the case code and title exactly as in `test-cases.md`. A case not run on this environment is **Not run**, with the reason in **Expected vs observed** ("Skipped — no `e2e` hook", "not in this check's scope").

**Leave out** (this report goes outside the team): localhost and internal hosts, ports, commands, container or pod names, file paths, transcripts, raw logs, secrets, team and member names, and a team "we" (write "I" or neutral). Use the environment names the QA team knows.

**Where it goes:** Raynor writes it to the tracker after the user approves (`tracker.md`): on top of the configured `tests_sample` field (Jira), as an issue comment (GitHub), or it stays in `nova-deploy-qa.md` (pasted text, or no field configured). Nova never writes to the tracker.

## Check before you report

- [ ] Every E2E result came from the `e2e` hook, or says "Skipped — no `e2e` hook".
- [ ] The QA report lists every case in `test-cases.md`, in order, with no tables, and the counts match.
- [ ] The QA report has no hosts, commands, paths, secrets, or team names.
