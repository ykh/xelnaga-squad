# Playbook: approval gates

How to ask the user to approve, confirm, or choose content the team produced: a plan, a commit message, a PR, a tracker write, a message to post. Raynor reads it before every gate; members read it to know what they must not do.

## Who asks

- **Raynor** asks the user with `AskUserQuestion`.
- **Izsha** asks for its own work only. **Artanis** asks for its own eval run gates only, after a one-line note to Raynor (`eval.md`).
- **Members never call `AskUserQuestion`.** At a question, take the answer from the plan, Raynor's brief, or `brief.md`. When none of them answers it, stop with `NEEDS-DECISION` (the options and your recommendation) or `BLOCKED` (what is missing and why). Raynor asks the user and sends the answer back.

## Show before you ask

The user sees only the reply text. They do not see your reasoning, tool output, files you wrote, or member reports.

1. **Put the full content in the same message**, right before the question. Use fenced blocks for messages, bodies, and drafts; tables for field, label, or status changes.
2. **Paste it; never point to it.** Do not write "above", "the draft", or "see the file" unless the content is in visible reply text in this message or the previous one.
3. **A `preview` is optional.** Where the question tool shows an option's `preview`, put the content in the approve option's preview too (for long content, the first ~40 lines, ending with "full text in the reply above"). Some clients refuse previews; then the reply text alone carries the content, so nothing is lost. When a question is refused because of a preview, ask it again at once with label and description only.
4. **One approval per question card.** Do not mix a content approval with unrelated questions in the same card. Several independent questions may go in one call, one card each.
5. **After an edit, show the full content again** before you ask again, never only the changed part.
6. **The user says they cannot see it:** stop, paste it, and ask again.

A page may hold the content instead when the content is a page (the Plan page at gate 1): publish or update the page first, then put its link in the question.

## Approve exactly what you will do

- The approved content is what gets written: the same commit message, PR body, field value, or comment. Any change after approval needs a new approval.
- Tracker writes follow `tracker.md` (only Raynor, only after approval); commits and PRs follow `git.md` and `pr.md`, which may add stricter gates.
