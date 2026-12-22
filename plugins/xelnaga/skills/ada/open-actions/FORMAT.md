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

A key per person, used by `who` in the actions. `user` (the user) is required: its `label` is the user's title (the `title` setting, `config.md`) plus " (you)", and its `short` is the title.

```json
"user": {"label": "<title> (you)", "short": "<title>", "group": "user"},
"Sam":  {"label": "Sam · Product owner", "short": "Sam (PO)", "at": "@Sam", "group": "Sam"},
"Lead": {"label": "Raynor · Tech lead", "short": "Raynor", "group": "Team"}
```

- `group`: `user`, `Team` (a team member), or the person's own key (anyone outside the team).
- `at`: the @mention, required for people outside the team. Their open Ask and Check items get a message in the card, and their group gets **Copy all**.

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
| `context`, `why` | always | Shown in the item's dialog. Short is best; longer text may use the light markup below. The **first sentence of `context`** is its one-line summary: copied messages use only that sentence |
| `example` | optional | A worked example in words, with the same light markup; shown in an **Example** box under Context. Never copied into messages |
| `explain` | optional | The **In short** layer at the top of an open item: a TL;DR and up to 3 small visual blocks (below). It sums up; `context` and `example` keep the background |
| `raised` | always | `<time> · <who and where>`, for example `12 Nov 09:55 · Tychus, loop 3 build` |
| `history` | always | `[["12 Nov 09:55", "Raised while building"], …]` |
| `options` | optional | `[["label", "trade-off", true/false recommended, change], …]` — on an open Ask or Check, every option has its `change` (below) |
| `change` | open actions without options | What the action changes in the code, prompts, or config (below). Optional on closed actions ("What changed") |
| `rec` | open `ask` | Your recommendation, one short sentence |
| `need` | open `check` | What you need from them, one short sentence |
| `since` | `waiting` | `21 Nov 14:00` |
| `last`, `again` | `watching` | The last state seen (with its source and date) and the next check time |
| `by`, `waitsOn`, `waitedOn` | optional | Who runs it; what it waits on (`A21 release PR merged`); what it waited on, for a closed run |
| `row` | open actions | The card header, below |
| `outcome`, `decided`, `when`, `topic` | closed actions | The answer or result in one sentence; who decided (`<title>` for the user's decisions); when; a 2–6 word topic for its History line |

### `change` — what an action or option changes

The user sees, before deciding, what each choice does to the code, prompts, and config. A short diff per file, or one line when nothing changes:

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
- Never in copied messages: the previews are for the user only. No secrets or real env values: write the key and a placeholder.

### `explain` — help the user understand an item in seconds

Optional on any action. It is the quick layer; the long background stays in `context` and `example` (§ Long text), so do not repeat one in the other. When present, the item's Details start with it (above the question and options), and `why` shows as the "Why it matters" callout under it; Context and Example stay on Background. A closed action shows it before Context. Actions without it render as before.

```json
"explain": {
  "tldr": "Hold customer texts sent at night until 07:00, so customers are not woken.",
  "blocks": [
    {"kind": "compare", "title": "Today vs with quiet hours",
     "sides": [{"title": "Today", "tone": "bad", "lines": ["A 23:10 text reaches the customer at 23:10"]},
               {"title": "Quiet hours", "tone": "good", "lines": ["The same text waits until 07:00"]}]},
    {"kind": "flow", "lanes": [{"name": "A text at 23:10",
      "steps": [{"label": "Manager sends", "cap": "23:10"}, {"label": "Held", "cap": "quiet hours"}, {"label": "Customer gets it", "cap": "07:00", "tone": "good"}]}]},
    {"kind": "note", "tone": "warn", "text": "Needs `QUIET_HOURS_ENABLED=true` in production (A19)."}
  ]
}
```

- `tldr`: one plain sentence, no jargon (define a term in place if you must use it). Shown as the "In short" callout.
- `blocks`: at most 3 (the builder warns over 3). Use a picture or a table only where it helps. Each has an optional `title` and a `kind`:

| `kind` | Fields | Use it for |
|--------|--------|------------|
| `points` | `items`: `[[term, plain meaning], …]` (up to 6) | A small glossary or key facts, the term in bold on the left |
| `compare` | `sides`: exactly 2 of `{"title", "tone": good\|bad\|neutral, "lines": [up to 4]}` | This vs that, side by side (stacked on phones) |
| `table` | `cols`: 2–5 names; `rows`: lists of the same length (up to 6); `hi`: optional 0-based column to highlight | A small table of real values. A worked example in words goes in the action's `example` field instead |
| `flow` | `lanes`: 1–3 of `{"name"?, "steps": 2–5 of {"label", "cap"?, "tone"?}, "brk"?: {"after": <step index>, "text"}}` | Where data goes, box → box; `brk` puts a red ✕ with its text between step `after` and the next one, where something gets lost (stacked down on phones) |
| `note` | `tone`: info\|warn, `text` | One line to remember |

- Text in every field: one line, escaped; `Q<n>`/`A<n>` get tooltips; `` `backticks` `` show as code. Paragraphs and bullets belong in `context`, `why`, and `example`.
- Facts only, from `actions.md`, like every other field. `explain` is never copied into messages, but keep the user's plain voice.

### Long text: `context`, `why`, `example`

Plain sentences need nothing. For a longer field, the page knows four marks:

```json
"context": "From the release day, texts between 21:00 and 07:00 wait until 07:00.\n\nWhat store managers will see:\n- A text written at night is held, not sent.\n  - It goes out at 07:00 in the customer's time zone.\n- The chat shows it only if SAMPLE-8 ships too (Q6).\n\nThe switch is `QUIET_HOURS_ENABLED` (A19).",
"example": "A manager writes to a customer at 22:30.\n- The text waits until 07:00."
```

- A blank line (`\n\n`) starts a new paragraph.
- A line starting with `- ` is a bullet; two spaces before the `- ` make a sub-bullet (one level only).
- `` `text` `` shows as code: paths, keys, commands.
- `Q<n>` / `A<n>` get their tooltips as everywhere else, but not inside code.

Nothing else is rendered: headings, tables, `*` or numbered lists, bold, links, and code blocks show as typed, and the builder warns about them. It also warns when a field is over 1,500 characters, or when the first sentence of `context` is over 200 (copied messages use it). Write that first sentence so it stands alone; the rest is background for the card.

When every option of an action has no files and the same `note`, the card shows that note once under the options instead of once per option.

### `row` — an open card

```json
"row": {
  "verb": "Check with Dana:",
  "line": "add QUIET_HOURS_ENABLED=true to the production env, on at the release.",
  "meta": "Waiting since 20 Nov · no reply yet",
  "approve": "I sent Dana a reminder today; mark it sent."
}
```

- `verb` + `line` read as one plain sentence that fits the type ("Ask Sam:", "Check with Dana:", "Follow", "Run", "Share", "Approve").
- `meta`: one muted line, for example the waiting date, the last result, or the next check.
- `approve`: what **Approve** means for this action, written as the user would say it. **Skip** always means "leave it as it is".

## Writing rules

- **Short, nothing lost:** each sentence says one thing; dates, options, and history go in their fields, so the card stays short.
- **IDs get tooltips:** write other actions by their ID (`Starts when A18, A19 and Q13 are closed`); every `Q<n>`/`A<n>` that is on the page gets a tooltip. The builder warns about an ID that is not on the page.
- **Copied text leaves the team:** for Ask and Check to a person outside the team, `text`, the first sentence of `context`, `rec`, `need`, and `options` are copied into the message. They use the user's voice: no team or member names, no team "we". The builder checks all of `context` (not only the first sentence) and stops on them. `why` and `example` are never copied.
- **No secrets, tokens, or customer personal data** in any field.

## What the page does

- One status line, what each gate waits on (a button per blocking action), and a stage line.
- **One list of open actions**, one card each: the user's own first, then what blocks a gate, then the rest, then Xel's follow-ups.
- **Each card shows its type first** (an icon and a word from `type`, always grey, because colour means status) **and who must act** (from `who`: initial, name, and role), each in a fixed spot.
- **Filter:** All, You, each person with an open item, and Xel, with counts. On a person with several open Ask and Check items it offers **One message for all**: one combined message, so a person gets one message instead of several.
- **The answer strip**, on the card and in the dialog: what Approve means, **Approve · Skip**, and an optional comment that goes with either. A written comment shows on the card; a click on it edits it. Answers are kept on the device until they are sent; when a new build changes the chosen option or what Approve means, that answer is dropped and the page asks again (the comment stays).
- **A click on a card opens the item in a dialog**, with previous and next (they follow the filter). An open Ask or Check has the tabs **Details**, **Message to @name** (a person outside the team, with `at`), and **Background** (context, example, history); other items show what they have.
  - **Details** starts with the **In short** layer when the action has `explain` (TL;DR, up to 3 small blocks, Why it matters).
  - It shows **what each option changes**, with a **Choose** button per option, or **What changes** for other actions: the diff per file, marked **sketch, not written yet** or **in the branch**, or one line when nothing changes. Closed actions show **What changed** when they have a `change`.
  - **Message to @name** has a tab per format (Slack · Jira / GitHub · Plain), each showing the text as it will be pasted, with its own Copy button. Slack and Jira / GitHub copy formatted text; Plain copies plain text. Type the @mention again after you paste.
- **Send to Raynor**, in the bar that appears once there is an answer, posts every saved answer as one comment sent to Claude. It reaches the session that **published** the page, so Raynor publishes it. Where sending is not possible, the page copies the same text for Raynor's chat.
- On a phone (under 560px) the dialog fills the screen and the explain blocks stack.
- **History**: every closed action with its result, always visible, by stage, newest first; a click opens the item. It is a separate zone that never looks like open work: its own background and title, a state on every line, no cards and no answer buttons.
- The page declares the `comments` capability (`capabilities: {"comments": {}}` on the first publish).
