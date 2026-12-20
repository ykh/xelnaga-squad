# Playbook: code review

What Zeratul checks in each loop's review and how to write the findings. The design bar and the six scores come from `engineering.md` (§ **Review scores**); this playbook does not repeat them. Read-only: never edit code, commit, push, or post comments.

## Scope

The ticket's local changes against the base branch in the approved plan (else `git.base_branch` from the config, see `config.md`):

```bash
git log <base>..HEAD --oneline
git diff <base>...HEAD      # committed on the branch
git diff --staged           # staged
git diff                    # unstaged
git status --short          # untracked task files
```

Review the combined diff, not the whole repository, and read the code around each change when needed. State the base in the report. Review the diff against the approved plan, `brief.md`, and the AC.

## What to check (highest risk first)

Give each finding **one home** — do not repeat it under several points.

### Correctness

- Happy path, `None` or empty input, error paths, boundaries, concurrency or async behavior when relevant.
- Every expected failure has a deliberate outcome — a safe, visible fallback or a clear failure (`engineering.md` § **Error handling and fallbacks**). Flag swallowed errors, silent defaults on important fields (`data.get("price", 0)`), invented values, and unbounded retries.
- Callers outside the diff: does a changed signature, return value, or behavior break them? Search for usages.
- The change does what the AC and the plan say — no step missing, nothing extra.

### Design

Judge against `engineering.md`.

| Check | Look for |
|---|---|
| **Scope** | Only what the ticket needs: no unrelated refactors, drive-by cleanups, or extra files. |
| **Reuse** | Existing helpers, patterns, and config used when they fit. One-off logic that will be copied on the next similar ticket. A weak legacy pattern copied only for consistency. |
| **Overfitting** | This ticket's edge case hard-coded (special cases, magic strings, a forked flow) where a small shared rule or parameter would stay maintainable. |
| **Over-engineering** | Early abstractions, new layers, one-line wrappers, speculative "future-proof" code. |
| **Codebase fit** | Public APIs, contracts, schemas, and framework boundaries respected; the project's contributing guide followed when present. |

### Tests

- Changed behavior has tests, including edge, failure, and fallback paths for important flows.
- Regression coverage is not broken or removed without reason.
- Tests check behavior, not implementation details. Tests pass, per the results in `tychus-L<n>.md` and `nova-L<n>.md`.

### Security and operations

| Check | Look for |
|---|---|
| **Auth** | Missing or weakened authentication or authorization checks; access to another user's or tenant's data. |
| **Secrets** | Keys, tokens, or passwords in code, config, tests, logs, or fixtures; real env values in examples. |
| **Input validation** | Untrusted input reaching queries, shell commands, file paths, templates, or redirects (injection, path traversal, SSRF); validation only at the boundary that matters. |
| **Data exposure** | Personal data in logs, errors, or responses; over-broad API fields; unsafe defaults. |
| **AI** (when a model, prompt, or model output is touched) | Prompt injection from user or third-party text; model output used without validation; sensitive data sent to the model; missing timeouts, retry limits, or cost limits. |
| **Operability** | Useful logging for failures and fallbacks, config and env changes, migrations, backward compatibility, rollout safety. |

Write "no concerns" under **Security notes** when that is true. A real problem also goes to **Blocking** or **Follow-ups**.

### Performance

N+1 queries, needless network calls, repeated expensive work, loading large datasets, blocking I/O in the wrong place, algorithms that do not fit the expected data size. No early optimization requests.

### Maintainability

- Names, flow, and structure another developer can follow without jumping between files.
- Docstrings and comments per `code-docs.md`; the user's debug comments and prints kept (`engineering.md`).
- The project's formatter and linter clean on changed files; new task files tracked (`git status` shows no task file as `??`).
- Docs or contracts updated when public behavior or an integration changed.

## Severity

| Kind | Meaning |
|---|---|
| **Blocking** | Must be fixed before the Definition of Done: wrong behavior, a real security or data risk, an unsafe fallback, missing tests for important changed behavior, scope drift or over-engineering that hurts the change. |
| **Follow-up** | Worth doing but not blocking: simplifications, reuse ideas, naming, docs gaps, layout. |
| **Residual risk** | Not a defect in the diff, but something the user should know: an untested environment, an external dependency, an assumption. |

Do not block on style nits when behavior is correct and matches nearby code. Python layout findings are follow-ups unless they hide a real defect. Correctness or Risk handling at 1–4 means **Request changes** (`engineering.md`).

## How to write a finding

Number findings so Raynor can turn them into fixes (`RV1`, `RV2`, …; keep the same number across loops). Each one:

```markdown
**RV3 — Retry loop has no limit** · `orders-service/client.py` L42–L58
- **Why:** a timeout from the payment API retries forever and blocks the worker.
- **Fix:** retry only timeouts and 5xx, at most 3 times with backoff, then raise `PaymentUnavailable`.
```

- **File and line** for every finding; the function name when lines may move.
- **Why** in one or two plain sentences: the concrete effect, not a rule name.
- **Fix:** a suggested change, short; a small code snippet only when words are not enough. Never apply it yourself.
- One idea per finding. No essays; do not paste the full diff.
- For loop 2+, mark each earlier finding **fixed**, **still open**, or **new**.
