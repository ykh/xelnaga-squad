# Playbook: code docs

How the team writes docstrings and comments. Tychus applies it to the code they add or change; Zeratul checks it in review. The scope is always the ticket's changed code — never a whole-repo documentation pass.

## Style

- **Python:** Google-style docstrings by default. Use another style (PEP 257, NumPy, Sphinx) only when the project already uses it consistently or the plan says so; never mix styles in one file.
- **Other languages:** the project's own convention (for example JSDoc, KDoc, GoDoc, `///` doc comments), with the same rules below on when and what to write.

## When to document

- **Modules, classes, functions, and methods — private ones too** (names that start with `_`): add a docstring when the contract is not clear from the name and type hints alone. Do not skip a member only because it is private.
- **Non-obvious behavior, invariants, or workarounds:** a docstring or an inline comment.
- **Skip** self-explanatory code (trivial helpers, obvious one-liners) — the same bar for public and private.

## Docstrings (Google style)

- A one-line **imperative** summary ("Load a record by id."), then a blank line before any section.
- `Args`, `Returns`, and `Raises` only when they add meaning beyond the type hints: constraints, units, side effects, special values.
- **Plain prose.** No reST or Sphinx markup (double-backtick literals, `:class:` roles). Names are already in the signature; do not wrap them again as inline code.
- Present tense, clear B2 English.

```python
def fetch_record(record_id: str, *, force: bool = False) -> Record:
    """Load a record by id.

    Args:
        record_id: Stable identifier for the record.
        force: Bypass the cache when True.

    Returns:
        The loaded record.

    Raises:
        NotFoundError: No record exists for this id.
    """
```

## Complete or not

A member in the changed code needs a **complete** docstring when any of these is true:

- No docstring, or an empty or placeholder one (`"""..."""`, `"""TODO"""`).
- The summary is not imperative, is vague, or uses reST markup.
- A parameter needs meaning beyond its type hint, but there is no `Args` section.
- The return value needs meaning beyond its type (for example `None` means "not found", a sentinel, error vs success), but there is no `Returns` section.
- Callers must handle an exception, but there is no `Raises` section.

An existing one-line docstring is not "done" when one of these still applies. Do not add empty sections or repeat type hints on trivial members (`def get_id(self) -> str` with an obvious summary).

## Schema and config models

- Class docstring: one line on what the model represents.
- Field meaning goes in the field itself (`Field(description=...)` or the project's equivalent), not repeated in the class docstring.

## Inline comments

- Explain **why**, invariants, trade-offs, and workarounds — not what the next line does. Prefer clearer code over a comment.
- Follow-ups with a ticket: `TODO(<KEY>):`, for example `TODO(PROJ-123):`.
- No secrets, personal data, or commented-out dead code that the team added.
- Cross-cutting design belongs in a design doc or the plan, not in long comment blocks in source files.

## What not to do

- Do not remove or rewrite the user's debug comments, `TODO` / `FIXME` notes, or prints — see `engineering.md` § **Keep the user's debug comments and prints**.
- Do not delete comments that explain why something exists or a business rule.
- Do not strip an existing docstring to "clean up"; tighten it instead, on public and private members alike.
- Do not add line-by-line narration of what the code does, and do not document code outside the ticket's changes.

## Checklist (Tychus before reporting, Zeratul in review)

1. Every new or changed member in the diff meets **When to document** and **Complete or not**.
2. Docstrings use one style per file, plain prose, imperative summary.
3. Inline comments say why, not what; no secrets, no new dead code.
4. The user's debug comments and prints are still there.

Gaps go under **Follow-ups** in Zeratul's report, unless a missing or wrong docstring hides a real defect (for example a wrong `Returns` that misleads callers).
