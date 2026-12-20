# Playbook: the ticket tracker

The team reads tickets from one tracker and, after the user approves, writes a few things back. `tracker.type` in the config (`config.md`) picks the tracker. Pasted ticket text works with every type. When the config has a `tracker.description` (the user's own words about a tracker Xel has no adapter for), read it at the ticket start so you know the tool and how the user works; the ticket still comes as pasted text.

## The ticket key

| Input | Key | Example |
|-------|-----|---------|
| Jira key or URL | the Jira key, upper case | `PROJ-123` |
| Linear key or URL | the Linear key, upper case | `ENG-123` |
| GitHub issue number or URL | `GH-<number>` | `GH-42` |
| Pasted text with no key | `NO-TICKET-<slug>` (3–5 words, kebab case) | `NO-TICKET-export-csv-timeout` |

`<key>` is the same in lower case (session names, plan file names). A bare number (`42`) is a GitHub issue when `tracker.type` is `github`; otherwise ask. A `PROJ-123` key is Jira or Linear by `tracker.type`; when the type is neither, ask.

## Reading a ticket

| What | Jira | GitHub Issues | Linear | Pasted text |
|------|------|---------------|--------|-------------|
| Read | the Atlassian connector (`getJiraIssue`, Markdown format) on `tracker.jira.site` | `gh issue view <n> --repo <repo> --json title,body,labels,assignees,milestone,state,comments,url` | the Linear connector's tool that reads one issue by its key; say which tool you used | the text as given |
| Title, type, priority | fields | title; type and priority from labels when present | title; priority and labels when the connector returns them | first line; ask when unclear |
| Acceptance criteria | the description or an AC field | the issue body (a checklist or an "Acceptance criteria" heading) | the description | the text |
| Links | issue links (blocks, blocked by, parent) | "#123" references, linked PRs (`gh pr list --search "<n>"`) | the links and parent the connector returns | URLs in the text |
| Product owner, QA lead | `fields.product_owner`, `fields.quality_owner` | the assignee and the issue author; ask when unclear | the assignee and the creator; ask when unclear | ask |
| Status | the status and its category | open / closed, plus labels | the status the connector returns | none |
| Estimate | `fields.story_points`, `fields.qa_story_points`, `estimate_labels`, or an `Estimate:` comment | a label with `labels.estimate_prefix`, or an `Estimate:` comment | the estimate, when the connector returns one, or an `Estimate:` comment | none |

**Linear** is minimal for now: read what the connector returns, and never guess what a tool does from its name alone. A field it does not return is "not shown by the connector", not empty.

**Field names, not ids.** Find a Jira field by its name in the issue's field list. When a configured field is not found, say so once and skip what needs it.

**Not readable** (no connector, `gh` not logged in, no access): say what failed and why, and stop with `BLOCKED`. Never guess the ticket's content.

## Writing to the tracker

**Only Raynor writes, and only after the user approves the exact content** (`gates.md`). Members never write to the tracker.

| Write | Jira | GitHub Issues | Linear | Pasted text |
|-------|------|---------------|--------|-------------|
| Estimate | `fields.story_points` / `fields.qa_story_points` and the `estimate_labels` (add only; never remove other labels) | add the `estimate_prefix` label (`points:3`) | drafted for the user (see below) | not written; stays in `estimate.md` |
| Estimate on a label or time scale | a comment whose first line is `Estimate: <value>` (`Estimate: M`), plus the `estimate_labels` | the same comment | drafted for the user | not written; stays in `estimate.md` |
| QA report after a deploy | the `fields.tests_sample` field: the new report on top, then `---`, then the old content unchanged | a comment on the issue | drafted for the user | not written; stays in `nova-deploy-qa.md` |
| Ready for QA | the transition to `statuses.ready_for_qa`, then read the status back | add `labels.ready_for_qa` | drafted for the user | none |
| A comment | `addCommentToJiraIssue` | `gh issue comment` | drafted for the user | none |

**Linear writes:** use a connector tool only when its own description clearly says it does that write (adds a comment, sets the status or the estimate); then read the result back. Otherwise draft the exact text for the user to paste, and say so at the gate ("No Linear tool for this write: here is the text to paste").

**Estimates follow the scale** (`config.md`, `estimates`). Only a number on a numeric scale goes into a numeric field or a points label; a label (`M`) or a time value (`2 days`) never does: it is proposed as a comment instead, shown at the gate like any tracker write. With `who` = `one`, the one value goes where the Dev value goes; with `none`, nothing is written.

When a configured field or label is empty, skip that write and say so in the gate ("No Tests Sample field configured: the report stays in `nova-deploy-qa.md`").

**Never overwrite.** Read the current value first. For a text field, put the new text on top and keep the rest exactly as read; read it back after the write. When the field holds anything Markdown cannot keep (images, mentions, embedded links), do not write it: show the user the text to paste and let them do it.

A write that failed or timed out: read the current value first; never retry blindly.

## Links on pages

Ticket keys on pages link to the tracker (`https://<site>/browse/<KEY>` or the issue URL) and get a hover card (`pages.md`). A `NO-TICKET-…` key has no link.
