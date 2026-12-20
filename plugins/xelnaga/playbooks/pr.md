# Playbook: the pull request

How Raynor opens the task PR at gate 2, after the commits (`git.md`). Only Raynor reads it. Members never push or open, edit, or comment on a PR.

## Scope

- **One PR per repository that changed**, from the task branch to `git.base_branch` (config, `config.md`; default: the repository's default branch). Each PR links the others.
- Fetch the base first: `git fetch origin <base_branch>`. The PR holds the branch's commits only:

  ```bash
  git log origin/<base_branch>..HEAD --oneline
  git diff origin/<base_branch>...HEAD --stat
  ```

- `git status --short` not clean → warn: those changes are not in the PR. Commit them first (`git.md`) or name them as left out.
- An open PR for the branch already exists (`gh pr list --head <branch> --state open`) → update it with `gh pr edit` after the same gate, instead of a new one.

## Title

Use the repository's rule when it has one (a CI title check, `CONTRIBUTING.md`, the style of recent merged PRs: `gh pr list --state merged --limit 10`). Otherwise write the title in the commit style of `git.md` § 3 (the `git.commit_style` setting; Conventional Commits by default), ≤ 72 characters:

| Tracker | Title |
|---------|-------|
| Jira | `fix(PROJ-123): keep CSV export under the timeout` |
| GitHub Issues | `fix: keep CSV export under the timeout` (the body closes the issue) |
| Pasted text | `fix: keep CSV export under the timeout` |

## Body

**Use the repository's own PR template when there is one.** Look for, case-insensitive: `.github/pull_request_template.md`, `.github/PULL_REQUEST_TEMPLATE/` (several files → pick the one that fits the change, or ask at the gate), `pull_request_template.md` at the root, and `docs/pull_request_template.md`.

With a template:

- Keep its headings, order, and checklists. Fill every section; write `N/A` instead of deleting one.
- Tick a checkbox only when the team's evidence shows it is true (tests run, docs updated). Leave the rest unticked and say why at the gate.
- Put the ticket link where the template asks for it; else in a line at the end.

No template → use this default body:

```markdown
## Summary
<One or two sentences: what this PR changes, in plain words.>

## Why
<The problem or goal, from the ticket. Who is affected.>

## Changes
- <A change and its reason, one line each. Group by area, not by file.>

## How it was tested
- <Unit tests: what they cover, the result.>
- <E2E or manual checks: the cases and the result, or "Skipped — no E2E hook in the config".>

## Risks and rollback
- <What could break, and where to look.>
- <Deployment needs: new env vars (full names), migrations, manual steps. Or "None".>
- <Rollback: revert this PR, plus any extra step.>

## Follow-ups
- <Work found but left out of scope, or "None".>

## Ticket
<The ticket link — see below.>
```

**Content rules (with or without a template):**

- Write for a reviewer who has not seen the task. Outcome first; short lines.
- Take the facts from the plan, the commits, the diff, and the final reports. Do not invent claims.
- **How it was tested:** a summary of the real results (case IDs, pass and fail counts). Never a workspace path: reviewers cannot open it. A long report goes in a collapsed block (`<details><summary>Test details</summary> … </details>`), summarized when needed: GitHub limits a body to 65,536 characters.
- **Deployment needs:** read the diff before writing `None` (env example files, config, migrations, new external services, feature flags). Plain text only.
- **Diagram:** add one small Mermaid diagram under Summary only when the PR changes a flow, a call order, or routing logic. Skip it for small fixes.
- Several repositories → a "Related PRs" line with the other PR links (add them after the others exist, with `gh pr edit`).
- No commit hashes or git mechanics unless a reviewer needs them.

## Ticket link

| Tracker | In the body |
|---------|-------------|
| Jira | `https://<tracker.jira.site>/browse/PROJ-123` |
| GitHub Issues | `Closes #42` when the PR finishes the issue, else `Refs #42`. Issues in another repository: `Closes your-org/your-repo#42`. |
| Pasted text | Nothing. |

## No team names

The PR leaves the team. Its title and body never mention Xelnaga or Xel, a member's name, the team's files, loops, pages, or gates, and never use a team "we" (team.md § Outside the team, no team names). Write "This PR …" or plain statements. Check this before the gate.

**No AI attribution:** no "Generated with Claude Code" line, no `Co-Authored-By: Claude …`, and no mention of Claude or another AI tool in the title or body — even when the tool's own defaults add one. Add it only when the `git.ai_attribution` setting is `true` (`config.md`).

## The PR gate

1. Show, in the same message, for each PR: the repository, `<branch>` → `<base_branch>`, the commit list, then the **full title** in one fenced block and the **full body** in a second one. When the body holds its own fenced blocks, wrap it in a four-backtick fence.
2. Ask (`gates.md`): **Push and create the PR (recommended)** / **Change it — my notes** / **Not yet**. Name any reviewers, labels, or draft state the user should decide in the same question.
3. After a change, show the new title and body in full and ask again.

Nothing is pushed or created without the user's yes. Raynor asks with `AskUserQuestion`.

## Create (after the yes)

Write the approved body to `<workspace>/xelnaga/<KEY>/pr-body-<repo>.md`, then:

```bash
git push -u origin <branch>
gh pr create --base <base_branch> --head <branch> \
  --title "<approved title>" --body-file <workspace>/xelnaga/<KEY>/pr-body-<repo>.md
```

Add `--draft`, `--reviewer`, `--label`, or `--assignee @me` only when the user chose them. Never force-push. A failed push or create → show the error and stop; do not retry in a loop.

Then read it back: `gh pr view <branch> --json url,number,title,baseRefName`. Write the PR link on the board and in `final-report.md`. With several repositories, add the "Related PRs" line to each body now (`gh pr edit <n> --body-file …`).

## Never

- Create, edit, or push before the user's yes on the exact title and body.
- Target a branch other than `git.base_branch` unless the user said so.
- Merge the PR, or ask reviewers on the user's behalf beyond what they chose.
