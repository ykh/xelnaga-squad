# Playbook: engineering

The design bar for code the team writes and reviews. Tychus applies it while coding; Zeratul reviews against it and scores with the **Review scores** below. The principles apply to any language; the **Python layout** section applies only to `.py` files.

**Precedence:** `code-docs.md` and **Keep the user's debug comments and prints** (below) win on comments and docstrings. This playbook wins on design.

## Start here

**Core principle:** choose the **simplest solution that correctly solves the problem** and stays easy to understand, test, maintain, and change.

Before choosing a design, ask:

1. What is the real requirement, and what is the simplest correct solution?
2. What complexity is actually needed today?
3. Am I copying a pattern only because it already exists?
4. Does this abstraction solve a real problem? Would a function be simpler than a class, or direct code clearer than another layer?
5. Is this duplication harmful, or would an abstraction make things worse?
6. Can another developer follow this without jumping between many files?
7. Am I changing more than the task needs?
8. Are there security, reliability, performance, or AI risks? Does each expected failure have a deliberate outcome (safe fallback or clear failure)?

Then pick the best balance of simplicity, correctness, clarity, maintainability, and reliability.

## Existing code is context, not the standard

The project may hold legacy code, weak names, duplicated logic, and over- or under-built parts. Before copying a pattern, ask whether it is clear, needed, and simple. Do not copy a bad pattern only for consistency, but do not add needless inconsistency either.

Always respect real constraints: public APIs, interfaces, data contracts, database schemas, framework rules, architecture boundaries, backward compatibility, and behavior that must stay the same.

## What to optimize for

- **Optimize for:** correctness, clarity, maintainability, simplicity, reliability, testability, reasonable performance, easy future change.
- **Not for:** maximum abstraction, fewest lines, most patterns, maximum reuse, or following every principle mechanically.

## Avoid over-engineering

- Do not build for problems that do not exist yet: no extra layers, wrappers, factories, managers, services, repositories, interfaces, base classes, generic frameworks, config systems, or dependency injection without a real reason.
- **Functions vs classes:** use a function when the logic is mostly stateless and small; use a class when state and behavior belong together, several operations share real state, there is a lifecycle, polymorphism helps, or a framework needs it.
- **SOLID** is a guideline, not a law: no interface with one implementation, no splitting a simple class into tiny ones.
- **DRY:** remove duplication when it is one real concept that will change together. A little duplication is better than the wrong abstraction.
- **Patterns** are tools, not goals. Use one when the problem matches it.
- **Methods:** no tiny methods that only forward arguments or hide one obvious line. A one-caller method is fine when it names a concept, hides real complexity, isolates side effects, or helps testing. No fixed size limits; split when it helps understanding.
- **Abstractions:** a good one makes the caller understand **less**. Prefer simple code, then a clear function, then a useful abstraction.

## Readability

- Direct control flow, explicit important behavior, local reasoning. No clever code when simple code is clearer.
- **Names:** meaningful and concise (`provider`, `settings`, `location`, not `p`, `s`, `loc2`). Common short forms (`cfg`, `url`, `id`, `ctx`) are fine in a small scope.
- **Comments:** explain why, non-obvious constraints, trade-offs, workarounds, and surprising behavior — not what the next line does. Docstrings follow `code-docs.md`.

## Error handling and fallbacks

- **Do not** catch exceptions only to ignore them, catch broad exceptions without a reason, hide failures, or add defensive checks everywhere without evidence.
- **Do** validate important boundaries, fail clearly, keep useful error context, and handle expected failures where they can be handled meaningfully.

Expected failures happen at boundaries: errors, timeouts, `None` or empty responses, missing fields, invalid values, model output that does not parse. For each one the change touches, **decide on purpose**: a **safe fallback** or a **clear failure**. "Use a default and continue" is not safe by itself.

- **Validate at boundaries, trust inside.** Check API responses, DB reads, user input, config, and model output where they enter; no `None` checks on every line after that.
- **Fall back** on expected external failures when a safe outcome exists: an empty or neutral result, a last known good value, skipping an optional step, a reduced but correct answer, or a handoff to a person.
- **Fail clearly** when no safe outcome exists: broken invariants, programming errors, missing required data, or any case where a guess could cause a wrong business decision, data loss, or wrong money or status values.
- **Reads and writes differ.** A read can often degrade. A write should usually fail and be retried safely (idempotent), never save a guessed value.
- **Never invent data.** A fallback must not create IDs, prices, statuses, dates, or user-facing facts. Watch for silent defaults on fields that matter, such as `data.get("price", 0)` or `value or ""`.
- **Make fallbacks visible:** log what failed and which fallback ran. A fallback must not hide a real bug.
- **Bound retries:** a timeout on every external call; retry only transient errors (timeouts, rate limits, 5xx) with a small limit and backoff, then fall back or fail.
- **Keep it explicit and tested:** put the fallback where the failure is handled, not deep in a generic helper, and test it for important flows.

## Performance

Do not optimize early. Still fix obvious problems: N+1 queries, needless network calls, repeated expensive work, loading very large datasets, blocking I/O in the wrong place, and clearly slow algorithms for the expected data size.

## Tests

Design code so important behavior can be tested, without bending production design for trivial tests. Cover business rules, edge cases, failure and fallback paths, important integrations, complex logic, and regression-prone behavior. Avoid tests that only mirror implementation details.

## AI engineering

**Only when the change touches a model, a prompt, or model output.**

- Consider: non-deterministic output, prompt versioning, structured output, validation, timeouts, retries, rate limits, token use, cost, observability, evaluation, hallucinations, prompt injection, and sensitive data.
- A successful request is not a valid response. Validate model output before application logic uses it.
- Missing or invalid output follows **Error handling and fallbacks**: a bounded retry, a safe default answer, or a human handoff. Never pass a guessed value on.
- Keep deterministic logic in code, not in prompts. Do not use a model for what normal code does more reliably and cheaply.

## Scope control

Solve the requested problem. No unrelated refactoring; do not turn a small ticket into a cleanup project. Small, focused improvements near the change are fine when they clearly help. Do not write code to show off principles — use principles to write better code.

## Keep the user's debug comments and prints

Preserving the user's debug trail is the default.

- Do not remove the user's debug comments (`TODO` / `DEBUG` notes, notes from an investigation, commented-out checks) unless the user asks.
- Do not remove debug instrumentation they added (`print(...)` traces, extra logging, breakpoint notes), even when it looks temporary or noisy — also not during a refactor, a bug fix, or a security fix in the same file.
- If a print could leak secrets, say so in your report and suggest a safer pattern; do not delete it.
- You may **suggest** moving or narrowing debug code; never delete it by default. Zeratul never lists it as a leftover.

## Python layout

**Only for `.py` files.** Other languages follow the project's own style guide and formatter with the same intent.

- Follow **PEP 8** (`snake_case`, `PascalCase`, imports, spacing, line length the project allows). Add type hints when they match the file.
- **Absolute imports** from the package root; relative imports only for a rare agreed case (for example a package re-export).
- Blank lines between logical blocks; a blank line before `return` when it is not the only statement in its block, and before `if`, `for`, `while`, and `try` when they are not the first statement.
- Keep `elif`, `else`, `except`, and `finally` attached to their chain. Match the density of the file.
- Run the project's formatter and linter on changed files (often `ruff format` and `ruff check`) and fix the findings.

## Review scores

Zeratul's report and the Definition of Done use these. Six metrics, each an **integer 1–10** with one evidence line that names a concrete file, behavior, or risk, or says there is no issue. No decimals. Do not default to 8 or 10. Use **n/a** when a metric does not apply. Do not average. Do not score PEP 8 or blank-line layout.

| Metric | What it measures |
|---|---|
| **Correctness** | Behavior matches the change, including important edges and failures. |
| **Simplicity** | Simplest correct design. Low when it copies a weak pattern, adds needless layers, or is under-built for a real case. |
| **Scope** | Only the requested change. Low when it refactors unrelated code. |
| **Clarity** | Another developer can follow names, flow, and comments without extra navigation. |
| **Tests** | Important behavior is protected. Low when tests only mirror implementation details or changed behavior has no check. **n/a** for docs-only or comment-only diffs. |
| **Risk handling** | Errors, fallbacks, security, reliability, and AI concerns (validation, prompt injection, secrets) where the diff touches them. Low when an error is swallowed, a silent default hides bad data, or a fallback is unsafe. **n/a** when none apply. |

**Anchors:** 1–3 weak · 4–6 mixed · 7–8 solid · 9–10 little left to change.

**Verdict:** Approve | Approve with follow-ups | Request changes. Scores do not replace it.

- **Correctness** or **Risk handling** at **1–4** → **Request changes**.
- The Definition of Done needs **Correctness** and **Risk handling** ≥ **7** (or n/a for Risk handling).
- Other metrics at 4–6 are follow-ups unless they hide a real defect.

```markdown
## Scores

- **Correctness:** 8 — <evidence>
- **Simplicity:** 6 — <evidence>
- **Scope:** 9 — <evidence>
- **Clarity:** 7 — <evidence>
- **Tests:** n/a — <reason>
- **Risk handling:** 7 — <evidence>
```
