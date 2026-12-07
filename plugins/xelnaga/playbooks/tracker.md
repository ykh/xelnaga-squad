# Playbook: the ticket tracker

The team reads tickets from one tracker and, after the user approves, writes a few things back. `tracker.type` in the config (`config.md`) picks the tracker. Pasted ticket text works with every type.

## The ticket key

| Input | Key | Example |
|-------|-----|---------|
| Jira key or URL | the Jira key, upper case | `PROJ-123` |
| GitHub issue number or URL | `GH-<number>` | `GH-42` |
| Pasted text with no key | `NO-TICKET-<slug>` (3–5 words, kebab case) | `NO-TICKET-export-csv-timeout` |

`<key>` is the same in lower case (session names, plan file names). A bare number (`42`) is a GitHub issue when `tracker.type` is `github`; otherwise ask.

## Reading a ticket

| What | Jira | GitHub Issues | Pasted text |
|------|------|---------------|-------------|
| Read | the Atlassian connector (`getJiraIssue`, Markdown format) on `tracker.jira.site` | `gh issue view <n> --repo <repo> --json title,body,labels,assignees,milestone,state,comments,url` | the text as given |
| Title, type, priority | fields | title; type and priority from labels when present | first line; ask when unclear |
| Acceptance criteria | the description or an AC field | the issue body (a checklist or an "Acceptance criteria" heading) | the text |
| Links | issue links (blocks, blocked by, parent) | "#123" references, linked PRs (`gh pr list --search "<n>"`) | URLs in the text |
| Product owner, QA lead | `fields.product_owner`, `fields.quality_owner` | the assignee and the issue author; ask when unclear | ask |
| Status | the status and its category | open / closed, plus labels | none |
| Estimate | `fields.story_points`, `fields.qa_story_points`, `estimate_labels` | a label with `labels.estimate_prefix` | none |

**Field names, not ids.** Find a Jira field by its name in the issue's field list. When a configured field is not found, say so once and skip what needs it.

**Not readable** (no connector, `gh` not logged in, no access): say what failed and why, and stop with `BLOCKED`. Never guess the ticket's content.

## Writing to the tracker

**Only Raynor writes, and only after the user approves the exact content** (`gates.md`). Members never write to the tracker.

| Write | Jira | GitHub Issues | Pasted text |
|-------|------|---------------|-------------|
| Estimate | `fields.story_points` / `fields.qa_story_points` and the `estimate_labels` (add only; never remove other labels) | add the `estimate_prefix` label (`points:3`) | not written; stays in `estimate.md` |
| QA report after a deploy | the `fields.tests_sample` field: the new report on top, then `---`, then the old content unchanged | a comment on the issue | not written; stays in `nova-deploy-qa.md` |
| Ready for QA | the transition to `statuses.ready_for_qa`, then read the status back | add `labels.ready_for_qa` | none |
| A comment | `addCommentToJiraIssue` | `gh issue comment` | none |

When a configured field or label is empty, skip that write and say so in the gate ("No Tests Sample field configured: the report stays in `nova-deploy-qa.md`").

**Never overwrite.** Read the current value first. For a text field, put the new text on top and keep the rest exactly as read; read it back after the write. When the field holds anything Markdown cannot keep (images, mentions, embedded links), do not write it: show the user the text to paste and let them do it.

A write that failed or timed out: read the current value first; never retry blindly.

## Links on pages

Ticket keys on pages link to the tracker (`https://<site>/browse/<KEY>` or the issue URL) and get a hover card (`pages.md`). A `NO-TICKET-…` key has no link.
