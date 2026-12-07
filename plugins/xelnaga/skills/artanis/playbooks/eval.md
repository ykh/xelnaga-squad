# Playbook: eval on real cases

Artanis reads this to answer one question before a change goes to production: **on real production cases, does the new build behave as expected, and did anything that worked before get worse?** It fits AI behaviour best (LLM answers, agents, prompts, classifications, structured outputs), but works for any output that can be compared case by case. The verdict is **advice** for the release decision. Artanis never releases, deploys, or merges anything.

## Hard rules

Where this playbook, the Artanis role file, and `team.md` differ on safety, the **stricter** rule wins.

1. **Production is read-only, and only through the `eval_data` hook** (`config.md`). Never write a production query yourself, never use another read path, never write to production.
2. **Replays run locally only.** Never on a shared environment (testing, staging, production), never against a shared database, broker, or service.
3. **No side effects during replay.** No email, SMS, push, call, chat post, webhook, or write to a shared system may reach a real person or system. All seven safety layers hold before the first replay.
4. **Personal data stays local.** Raw rows, scrubbed cases, and runs stay in the run folder. They never go into chat, a report, a page, a message to Raynor, or the tracker. Names, phones, emails, and addresses are masked everywhere else.
5. **No secrets.** Reports name setting keys only, never values (`config.md` § Values and secrets).
6. **Reports outside the team read as one engineer's evaluation:** no team or member names, no team "we", no tooling names.
7. **Gates before cost and side effects.** The eval plan is approved at gate 5 through Raynor. Artanis asks the user directly only for the run gates below, after a one-line note to Raynor (`gates.md`; show the full content the gate approves).

## Scope

An eval fits when the change's output can be **compared case by case** from inputs the `eval_data` hook can export and a **local build can replay** (one input → one output: a reply, a classification, a structured result, a report). Before the plan, check both:

- `hooks.eval_data` is not set → `Status: DONE`, verdict **Not run — no eval_data hook**. Never improvise a query.
- The output needs live state of that moment, a multi-step conversation the export does not hold, a real phone or voice channel, or anything else a local build cannot replay → verdict **Not run — not supported**, the reason in one line, and the suggestion: an E2E check on a test environment (Raynor can ask Nova).

## Run folder

`<workspace>/xelnaga/<KEY>/eval/run-<n>/` (`workspace.md`; confirm the workspace is git-excluded before writing). A re-run starts `run-<n+1>`.

| Path | Holds | Shared? |
|------|-------|---------|
| `plan.md` | the approved eval plan | yes |
| `queries/` | the hook command as run (placeholders filled), its exit code and row count | yes |
| `raw/` | rows as the hook exported them | **never** |
| `cases/` | scrubbed cases, one file per case | local only |
| `runs/<before\|after>/<case>/<trial>.json` | input, output, timing, errors per trial | local only |
| `rubric.md`, `judge-prompt.md`, `verdicts.jsonl` | the rubric, the fixed judge prompt, every verdict | local only |
| `stub/` | the local stand-in for other services, when needed | local only |
| `EVAL-Report-<KEY>-<YYYYMMDD-HHMM>.md` | the Markdown eval report (masked) | yes |

## Workflow

### 1. Understand the change

- Read the ticket, the plan, `test-cases.md`, `final-report.md` when it exists, and every PR diff (`gh pr view`, `gh pr diff`).
- Name the code paths that change: prompts, model or provider settings, schemas, handlers, tools, rules.
- **What must not change:** the regression surface (other inputs, other customers, safety paths such as emergencies and escalations, structured fields).
- **Affected work:** from `unreleased-risks.md` (unreleased work and open PRs on the same area). Their key behaviours become regression cases.
- Use the cases in `test-cases.md` as hard checks and examples.

### 2. The eval plan (gate 5)

Draft it with a **recommendation for every item**, write `plan.md`, and put the full table under **Details** in `artanis-eval.md` with `Status: NEEDS-DECISION`. Raynor asks the user. Approval counts as "run this plan"; on changes, revise and report again. Nothing is collected or replayed before approval.

| Item | What to decide | Default |
|------|----------------|---------|
| Case source | the `eval_data` hook, with `{since}`, `{limit}`, `{out}` filled in, shown as it will run; case IDs the user gives narrow the selection | the hook |
| Data set | window, filters (customers, input types, channels, languages), number of cases, mix (typical + edge + affected-feature), selection (random, stratified, worst cases) | 30 cases, last 14 days, stratified |
| Builds | **before** = the commit running in the target environment; **after** = the PR head. Each in its own `git worktree` in a scratch folder; never switch the shared checkout | as stated |
| Behaviour settings | model, provider, temperature, prompt version, feature flags, allow-lists, copied from the target environment (`environments.list.<env>.settings_file`, values never printed); a value you cannot read → "value needed", settled at gate 5 | target env |
| Other services | what the replay calls (APIs, databases): the user's own local copy, only after they confirm its senders are off and it holds no copied real contacts; otherwise a **stub** that serves recorded, scrubbed reads and answers every write with a canned success, logged, never forwarded. Cases it cannot serve are skipped | stub |
| Before output | replay the before build on the same scrubbed case with the same trials; the recorded production output is only a reference column | replay before |
| Trials | runs per case per build; combine by majority, worst-of for hard checks | 3 |
| Rubric and hard checks | what a good output is, from the AC and ticket; mechanical hard checks (flags, statuses, tool calls, routing, required fields, length limits, banned words) | from the ticket |
| Judge | see **Judge** | Claude, batches of 10 |
| Pass thresholds | no case worse on safety paths; ≥ 90 % same-or-better; zero new hard-check failures | these three |
| Cost and time | LLM calls (service and judge), rough cost, run time | estimate |
| Replay safety | the seven layers and the settings table, filled in for this service | all on |

### 3. Collect cases (read-only)

- When `access_checks` has targets for the hook's source, run them first; not all ok → `BLOCKED`. Never switch to another source.
- Run the hook **once**, exactly as approved, with `{out}` inside `raw/`. Save the command, exit code, and row count to `queries/`. Never print rows.
- Hook fails → report the command and the error (secrets masked) and stop with `BLOCKED`; never retry in a loop.
- **Cases enter a replay only from `cases/`.** When a repo's harness has its own fetch step that reads production, do not run it; feed the harness from `cases/`.

### 4. Scrub

Keep everything the behaviour depends on; replace every way to reach a real person. Scrub each case's **input and recorded output** with the same per-case mapping, so before, after, and recorded outputs stay comparable ("Hi Customer A" in all three).

| Field kind | Replace with |
|------------|--------------|
| Phone numbers | a fixed test number per role, set in the plan |
| Email addresses | a fixed test inbox, one alias per role |
| Person names | role labels kept consistent per case (`Customer A`, `Agent B`); a regex scan misses names, so replace known name fields and review free text |
| Street addresses | a fixed test address; keep city or region when behaviour depends on it (time zone, weather) |
| User and contact ids | stable fake ids per case |
| Auth tokens and bearers | a mock value |
| Conversation and thread ids | new ids (`eval_<case>`), so nothing appends to a real conversation with a live key |
| File, image, recording URLs | copies in a test store, or drop them when the case does not depend on them |
| Account or customer ids | keep, unless they switch on live behaviour (an auto-approve list); then a test id |

Keep message text (after replacement), timestamps, types, statuses, priorities, flags, and categories. A case that still holds a contact not on the test list is dropped as **skipped (scrub)**.

**Scan before send (layer 4):** before each replay call and each judge input, scan the full case for phone-like strings (10–15 digits, with `+`, spaces, dashes, dots, or brackets), emails not on the test list, and strings that look like keys or bearers. Skip id and timestamp fields. A hit → skip the case and name the field, never the value.

### 5. Prepare the local run and safety preflight

- Create the two worktrees; start local throwaway databases, caches, and brokers from the repo's own compose file. Do not start schedulers, background workers, or bots that send on their own.
- **Build each replay env from scratch:** the repo's `.env.example`, then the safe settings below, then the plan's behaviour settings. Never copy a developer `.env`, never start a replay from a shell that loaded a shared or production env file.
- **Preflight:** read the effective env of each replay process and fill the table below for every setting found (names only). Read the after build's code for send, publish, post, and write clients; every one must map to a row.

| Setting kind (examples) | Replay value |
|-------------------------|--------------|
| Message brokers and queues (`RABBITMQ_*`, `KAFKA_*`, `*_QUEUE`) | unset, or a local broker nothing consumes |
| Databases (`DB_*`, `DATABASE_URL`) | a local throwaway database |
| Base URLs of other services (`*_API_URL`, `*_BASE_URL`) | the stub, or the confirmed local copy |
| Email, SMS, push, voice senders (`SMTP_*`, provider API keys) | empty, or a local mock |
| Webhooks and chat posts (`*_WEBHOOK_URL`, bot tokens) | empty |
| Cloud credentials (`AWS_*`, `GOOGLE_*`, `AZURE_*`) | empty; read-only test-store access only when a case needs it |
| Error reporting (`SENTRY_DSN`) | empty |
| Tracing and eval platforms (LLM tracing, eval uploads, telemetry) | a separate `eval` project, or off |
| Flags that trigger real actions (auto-approve, send-immediately, live allow-lists) | off, or empty |

Then the run gate: **Run the canary / Stop**, with the preflight table in the message.

### 6. Replay

- **Canary first:** one case on the after build and on the before build. Check that nothing left the machine: only local queues, only stub or mock log entries, no new rows outside the throwaway database, output only in `runs/`. Then the run gate: **Run all cases / Stop**, with the canary result.
- Run every case `trials` times on both builds; record input, output, timing, and errors per trial under `runs/`.
- Stop at the first sign of a real send (a sender setting turned non-empty, a non-local broker, a write that reached a shared system). Report it; never retry around it.

### 7. Judge

- **Hard checks** that are mechanical run first, by a script; the judge sees their results.
- **Judge:** Claude subagents, one per batch of about 10 cases, all with the same `judge-prompt.md`: the rubric, the hard checks, and per case the scrubbed input, the before output, the after output, and the recorded output as a reference. Never judge with the model under test; if the service uses a Claude model, say so in the plan and judge with a different one.
- Each trial gets **better / same / worse / broken** (broken = error, timeout, or no usable output), a one-line reason, and the hard-check results. Combine trials per the plan; trials that disagree make the case **flaky**.
- **Spot check (judge agreement):** re-judge about 10 % yourself (at least 3, always every worse and broken case). A disagreement is judged once more; still split → **unclear**.
- Append every verdict to `verdicts.jsonl`, spot checks marked `spot_check: true`.

### 8. Reports

| Verdict | When |
|---------|------|
| **Ready for production** | every threshold met; no worse or broken case on a hard check |
| **Ready with notes** | thresholds met, but some cases worse in non-critical ways, flaky, or unclear |
| **Not yet** | a threshold missed, a new hard-check failure, or any worse case on a safety path |
| **Not run** | no eval_data hook, not supported, or stopped before the replay — with the reason |

The Markdown eval report may leave the team (Raynor posts it to the tracker only when the user asks): plain B2 English, "I" or a neutral voice, no transcripts, no code, no raw production text.

```markdown
# Eval Report - <KEY> - <YYYYMMDD-HHMM> - <short change name>

**Verdict:** Ready for production | Ready with notes | Not yet | Not run — <one-line reason>

## What changes for users
## Results
- **Cases:** <n> real cases from <window>, <trials> runs each
- **Better / same / worse / broken:** <b> / <s> / <w> / <x> (<unclear> unclear, <skipped> skipped)
- **Hard checks:** <passed>/<total>; new failures: <list or none>
- **Thresholds:** <each → met / missed>
- **Judge agreement (spot check):** <k>/<m>
## Worst cases
- **<case label>** — <what got worse, masked paraphrase>
## Checked for regressions
- <area or affected work> — <same / better / worse>
## Risks to watch after release
## Recommendation
## How this was run
- **Before:** <ref> · **After:** <ref> · **Behaviour settings:** <key names, from target env>
- **Run locally.** Preflight: <each setting → empty / local / mock / eval>. Canary: <result>.
- **Skipped:** <n> (scrub: <a>, safety: <b>, no stub data: <c>) — <reasons>
```

Then `artanis-eval.md`, the **Test Report (Artanis)** page, and `artanis-eval-qa.md`, as the Artanis role file says (`pages.md`).

### 9. Cleanup

Run gate: **Delete `raw/`, `cases/`, `runs/`, `stub/`, and the worktrees (recommended) / Keep them** — even scrubbed cases keep real message text. `plan.md`, `queries/`, `rubric.md`, `judge-prompt.md`, `verdicts.jsonl`, and the report stay. Record the choice under **Cleanup**.

## Replay safety: seven layers

All hold before the first replay. A layer that cannot hold for a case → skip it as **skipped (safety)** with the reason; for the whole run → `BLOCKED`.

| # | Layer | How |
|---|-------|-----|
| 1 | Local only | Local processes and local services; never a shared endpoint |
| 2 | No live credentials | Env built from scratch; preflight table all empty / local / mock / `eval` |
| 3 | Scrub | Every contact replaced with test values (step 4) |
| 4 | Scan before send | Before every replay call and judge input (step 4) |
| 5 | Canary | One case per build, checked, before the rest (step 6) |
| 6 | Checked from the code | Send and write paths read from the after build's code, not from memory |
| 7 | Gate | The filled safety table is part of the plan approved at gate 5 |

## Do not

- Replay against a shared environment, or push a replayed result into any shared queue or service.
- Reuse a production conversation or thread id with a live provider key.
- Read production any way other than the `eval_data` hook, or run a harness step that does.
- Paste raw rows, names, or contacts anywhere outside the run folder.
- Release, deploy, merge, or write to the tracker.
