# Playbook: unit check

How Nova checks one class, function, or module by hand against the real local environment, for the cases marked **Manual (unit-check)** in `test-cases.md`. Nova reads it in a test run (Task B).

This is not a pytest-style test and not an E2E run. It answers: "What does this unit do today?" Results go in Nova's loop report (`nova-L<n>.md`).

## Rules

- **Never change product code.** A bug or odd behavior is a finding (pass / fail / skipped and what happened), not something to fix. Only Tychus edits product code.
- Read the implementation first. Cases follow real branches and contracts, not only the happy path.
- Never print or write a secret: mask tokens as `<REDACTED>` in URLs, headers, and bodies.
- A local run never writes to a shared environment's data. Keep hosts, databases, queues, and mocks local.

## Steps

1. **Bring up the environment the project's way.** Use what the plan, README, or Makefile names: for example `docker compose build` then `docker compose up -d --force-recreate` (so the containers match the current code and env), a dev server, or the project's virtual environment and REPL. When it is not clear how the project runs, stop with `NEEDS-DECISION`.
2. **Set env parity.** The plan's **Env parity** line names the target environment (`environments.default` when it names none) and the keys that change behavior (model, flags, thresholds). Read those keys from that environment's `environments.list.<env>.settings_file` (`config.md`):
   - Take only the plan's keys into the shell that runs the check. Never `cat` or `grep` the file to the screen.
   - Never edit `.env` files. When a key cannot reach the process without editing files, say so and stop with `NEEDS-DECISION`.
   - A key missing from the file: name it (key and file) under **Details**; `NEEDS-DECISION` when it matters for the result. Never guess a value.
   - Write the `Env:` line with key names only: each key **same as local** or **differs**.
3. **Locate the unit.** Note its full import path, public methods, config it reads, exceptions, and side effects (HTTP, disk, cache, database).
4. **Write numbered cases** from the code: **Case 1**, **Case 2**, … Cover what applies:
   - **Happy path:** typical input and the shape of the result.
   - **Configuration:** missing or invalid settings.
   - **Inputs:** empty, whitespace only, too large, wrong type.
   - **Errors:** 4xx / 5xx, timeouts, bad responses (as far as you can simulate safely).
   - **Repeat calls:** is a second call safe; does it change global state?
5. **Run each case in the service's own runtime** (inside the app container, or the project's virtual environment), with a short one-off call or script. Record each call's arguments and its return value or exception.

## Report in the loop report

Under **Details** in `nova-L<n>.md`, one block per unit. Use the same case numbers in the results table (`TST-…` code plus the case number).

```markdown
### Unit check — <module.Class or function> (TST-<AREA>-<NNN>)

- **Environment:** <container or host; how it was started>
- **Env parity:** <key names: same as local / differs>
- **Case 1 — <what is tested>:** Pass | Fail | Skipped
  - **Setup / Prerequisites:** <what must be true to judge it; settings named set / unset; or none>
  - **Call:** `<Class.method>(<args, secrets masked>)` → <return value, or exception type and message>
  - **Expected:** <what correct looks like>
  - **Evidence:** <short output, status code, log line, or key fields>
- **Notable behavior:** <2–4 sentences: does it match the code's intent?>
- **Not covered:** <what was not exercised, and why>
```

For an HTTP call, add **Request** (method, URL or path, body shape, secrets masked) and **Response** (status, material headers, body; long bodies cut with "…"). A skipped case still gets its **Setup / Prerequisites**: what was missing and what it would need.
