# Open Actions page — data format

The **Open Actions - <KEY>** page is built from one JSON file, `actions-page.json` in the ticket folder:

```bash
python3 <plugin>/skills/ada/open-actions/build.py --data actions-page.json --out actions-page.html
```

The builder checks the data and stops on any error, so it never writes a broken page. Warnings name things to look at. `sample-data.json` here is a complete example;. Never change `template.html` for one ticket: the layout is the approved one.

The JSON mirrors `actions.md` (Raynor's register, the source of truth). Copy its facts; never add, reword, or close an action yourself.

## Page

| Field | Content |
|-------|---------|
| `key` | The ticket key, for example `PROJ-123` |
| `title` | The ticket title, short (the chat title without the key) |
| `topic` | A few words for copied messages: "on PROJ-123 (`<topic>`)", for example `holding customer texts at night` |
| `headline` | Where the ticket stands, one short sentence, for example `On testing, release next.` The page adds the counts and what each gate waits on |
| `updated` | `23 Nov 2026, 10:05` |
| `version` | The page version stamp, `v<major>.<minor>-<yyyymmdd>-<hhmm>` (`pages.md`); bump the minor on every publish |
| `sample` | Only for samples: `true` shows the "made-up data" note |
| `people` | Who acts, below |
| `sections` | The ticket's stages, newest first, below |
| `actions` | Every action, below |

## People

A key per person, used by `who` in the actions. `CTO` is required.

```json
"CTO":  {"label": "CTO (you)", "short": "CTO", "group": "CTO"},
"Sam":  {"label": "Sam · Product owner", "short": "Sam (PO)", "at": "@Sam", "group": "Sam"},
"Lead": {"label": "T-Raynor · Tech lead", "short": "T-Raynor", "group": "Team"}
```

- `group`: `CTO`, `Team` (a team member), or the person's own key (anyone outside the team).
- `at`: the @mention, required for people outside the team. Ask and Check items for them get a message preview and copy buttons.

## Sections (stages)

Newest first. Exactly one has `"current": true`. They feed the stage line in the header and the History.

```json
{"id": "R", "title": "Release", "rail": "Release", "current": true, "when": "21 Nov → now"},
{"id": "L3", "title": "Loop 3", "rail": "Loop 3", "when": "12 Nov → 13 Nov"},
{"id": "B", "title": "Before loop 1", "rail": "Brief and plan", "when": "9 Nov → 10 Nov"}
```

Use the stages the ticket has reached: **Before loop 1**, **Loop 1 … n**, **Finish and eval**, **Deploy to testing**, **Release**.

## Actions

| Field | When | Content |
|-------|------|---------|
| `id` | always | `Q<n>` for a question (type `ask`), `A<n>` for every other type. Never reused or renumbered |
| `type` | always | `ask` (a question; the answer is text) · `check` (confirm something with a person) · `follow` (a ticket, PR, release, or team we wait on) · `do` (a step a person must take: a gate, a share, a login, a ticket to create) · `run` (a test run that needs a person or waits on something outside the team) |
| `sec` | always | The section id where it was raised; it stays there |
| `who` | always | The `people` key of who must act (for `follow`, who owns the thing we wait on; the team's own follow-ups use `Lead`) |
| `status` | always | `open` · `waiting` (on someone outside) · `watching` (a follow-up with a next check) · `done` · `dropped` |
| `planned` | optional | `true` on an open action that has not started yet (shows **Planned**) |
| `blocks` | optional | `Blocks plan` · `Blocks loop <n>` · `Blocks PR` · `Blocks deploy` · `Blocks release` · `Blocks eval` |
| `text` | always | The action in one sentence. For Ask and Check it is the question as sent |
| `context`, `why` | always | One or two sentences each; shown when the card opens |
| `raised` | always | `<time> · <who and where>`, for example `12 Nov 09:55 · D-Tychus, loop 3 build` |
| `history` | always | `[["12 Nov 09:55", "Raised while building"], …]` |
| `options` | optional | `[["label", "trade-off", true/false recommended, change], …]` — on an open Ask or Check, every option has its `change` (below) |
| `change` | open actions without options | What the action changes in the code, prompts, or config (below). Optional on closed actions ("What changed") |
| `rec` | open `ask` | Your recommendation, one short sentence |
| `need` | open `check` | What you need from them, one short sentence |
| `since` | `waiting` | `21 Nov 14:00` |
| `last`, `again` | `watching` | The last state seen (with its source and date) and the next check time |
| `by`, `waitsOn`, `waitedOn` | optional | Who runs it; what it waits on (`A21 release PR merged`); what it waited on, for a closed run |
| `row` | open actions | The card header, below |
| `outcome`, `decided`, `when`, `topic` | closed actions | The answer or result in one sentence; who decided; when; a 2–6 word topic for its History line |

### `change` — what an action or option changes

The CTO sees, before deciding, what each choice does to the code, prompts, and config. A short diff per file, or one line when nothing changes:

```json
"change": {
  "note": "The chat history shows a held text with its send time.",
  "from": "sketch",
  "files": [
    {"path": "notify_service/chat/history.py", "kind": "code",
     "diff": "@@ def history_item(message):\n     if message[\"status\"] == \"sent\":\n+    if message[\"status\"] == \"held\":\n+        return {\"label\": \"Scheduled for 07:00\"}"}
  ]
}
"change": {"note": "No code change: sharing a page.", "files": []}
```

- `note`: one sentence on what changes, or why nothing does.
- `from`: `sketch` (not written yet: what the code would look like) or `branch` (the real diff, already in the branch). Required when there are files.
- `files`: at most 3, the ones that show the change; `kind` is `code`, `prompt`, or `config` (env files, flags, deploy values). `diff` lines start with `+`, `-`, a space (context), or `@@ <function>`; keep each to the lines that show the change (the builder warns over 20). The full diff stays on the Code Changes page.
- Never in copied messages: the previews are for the CTO only. No secrets or real env values: write the key and a placeholder.

### `row` — an open card

```json
"row": {
  "verb": "Check with Dana:",
  "line": "add QUIET_HOURS_ENABLED=true to the production env, on at the release.",
  "meta": "Waiting since 20 Nov · no reply yet",
  "approve": "I sent Dana a reminder today; mark it sent."
}
```

- `verb` + `line` read as one plain sentence; the type is in the words ("Ask Sam:", "Check with Dana:", "Follow", "Run", "Share", "Approve").
- `meta`: one muted line, for example the waiting date, the last result, or the next check.
- `approve`: what **Approve** means for this action, written as the CTO would say it. **Skip** always means "leave it as it is".

## Writing rules

- **Short, nothing lost:** each sentence says one thing; dates, options, and history go in their fields, so the folded card stays short.
- **IDs get tooltips:** write other actions by their ID (`Starts when A18, A19 and Q13 are closed`); every `Q<n>`/`A<n>` that is on the page gets a tooltip. The builder warns about an ID that is not on the page.
- **Copied text leaves the team:** for Ask and Check to a person outside the team, `text`, `context`, `rec`, `need`, and `options` are copied into the message. They use the CTO's voice: no team or member names, no team "we". The builder stops on them.
- **No secrets, tokens, or customer personal data** in any field.

## What the page does

- One status line, a stage line, and a **Show** switch: All open · You · Others · Team; **Open all** / **Close all**.
- **Needs you**, **Waiting on others** (blocking first), **The team follows up**: one card per open action. The header folds the details (the question preview with copy buttons, context, history). Under it, always visible: **Approve · Skip · Comment**, the saved answer, and what Approve means.
- Opening a card shows **what each option changes** (Ask and Check) or **What changes** (other actions): the diff per file, marked **sketch, not written yet** or **in the branch**, or one line when nothing changes. Closed actions show **What changed** when they have a `change`.
- **Send all my answers** (top) and the bottom bar's **Send all as one batch** post every saved answer as one comment sent to Claude. It reaches the session that **published** the page, so Raynor publishes it. Where sending is not possible, the page copies the same text for Raynor's chat.
- **Ready to post**: one message per person with all their open Ask and Check items (Slack · Jira / GitHub · Plain).
- **History**: every closed action, folded, by stage, newest first.
- The page declares the `comments` capability (`capabilities: {"comments": {}}` on the first publish).
