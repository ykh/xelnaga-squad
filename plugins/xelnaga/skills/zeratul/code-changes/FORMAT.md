# Code Changes page — files and formats

The generator `cc.py` (standard library only) builds `Code Changes - <KEY>` from the real diffs. Zeratul writes the notes and the hand-written sections; the script writes the code. All files live in the ticket folder's `code-changes/`.

| File | Written by | What |
|------|-----------|------|
| `chunks.json` | `cc.py collect` | The diffs, split into chunks, with scopes and totals |
| `chunks-prev.json` | Zeratul (a copy of the last `chunks.json`) | For **New since L<n>** marks |
| `cards.json` | `cc.py render` | Every card id ever used on the page, with its title |
| `cards-prev.json` | Zeratul (a copy of the last `cards.json`) | Render checks the card ids against it |
| `notes-skeleton.json` | `cc.py collect` | One entry per chunk: old notes carried over, new ones empty with a preview |
| `notes.json` | Zeratul | One note per chunk key |
| `page.json` | Zeratul | Page facts |
| `content.html` | Zeratul | Hand-written sections with a `<!--CODE-SECTION-->` marker |
| `code-changes-page.html` | `cc.py render` | The page Raynor publishes |

## Commands

```bash
python3 <plugin>/skills/zeratul/code-changes/cc.py collect --repo <path>[:<base>] [--repo …] --target <base> --out code-changes [--notes code-changes/notes.json] [--no-untracked]
python3 <plugin>/skills/zeratul/code-changes/cc.py render --chunks code-changes/chunks.json --notes code-changes/notes.json --page code-changes/page.json --content code-changes/content.html [--previous code-changes/chunks-prev.json] --out code-changes/code-changes-page.html
```

- **Committed set:** `git diff <merge-base(base, HEAD)> HEAD`. **Uncommitted set:** `git diff HEAD` plus untracked files (left out with `--no-untracked`).
- With more than one `--repo`, file paths start with the repository folder name.
- Render stops on a missing note, an unknown tag, a `covers` key that does not exist, a new or changed function or method with no example (and no `no_example` reason) or no usages (and no `no_usages` reason), or a +/- count that differs from `git diff --numstat` (a line missing or shown twice). It warns when a note has more than 4 bullets or a "why" longer than about two lines.
- Render also stops on a broken [card id](#card-ids) and on [active HTML](#no-active-html).

## `chunks.json` (do not edit)

```json
{"generated": "2026-11-18 00:45",
 "repos": [{"name": "notify-service", "path": "…", "target": "main", "branch": "feat/…", "merge_base": "…", "head": "…", "commits": ["5560f8f feat(…): …"]}],
 "totals": {"committed": [163, 6], "uncommitted": [25, 3]},
 "chunks": [{"key": "bf957549f2", "set": "committed", "file": "notify_service/outbound/sms_sender.py", "kind": "code",
             "file_status": "modified", "rows": [["+", null, 33, "        now = self.clock()"]], "adds": 10, "dels": 3,
             "scope": [{"kind": "def", "name": "SmsSender.send", "status": "changed", "start": 23, "end": 37, "side": "new"}]}]}
```

- **key:** a hash of the file path and the chunk's changed lines. It stays the same while those lines stay the same, so notes carry over between loops, and a chunk that moves from uncommitted to committed keeps its note.
- **kind:** `code`, `test`, `prompt`, `doc`, or `config`, from the path. Tests fold under the code they cover; prompts get the **Prompt text** box.
- **rows:** `[sign, old line, new line, text]`, sign `+`, `-`, or a space for context.
- **scope** (the **In** bar): the definitions the changed lines sit in, with `new` / `changed` / `removed` and the line range in the new file (the old file for removed ones). When the parent is new, only the parent shows; a container that only holds a changed member shows the member.

## `notes.json`

```json
{"bf957549f2": {
  "title": "send(): hold at night, send otherwise",
  "why": "This is the one place every customer text passes through.",
  "does": ["Reads the clock and the store's zone, then …"],
  "examples": [{"given": "msg = {\"booking_id\": 1042, \"store_timezone\": \"America/Chicago\"}; clock = 21:30 Chicago",
                "call": "send(msg)",
                "returns": "{\"status\": \"held\", \"send_at\": 2026-11-18 13:00 UTC}",
                "src": "test",
                "note": "Nothing reaches the gateway."}],
  "used_by": [{"in": "ReminderJob.nudge_customer()", "where": "notify_service/jobs/reminder.py:27–28",
               "line": "result = self.sender.send(message)",
               "impact": "breaks",
               "note": "Reads <code>result[\"gateway_id\"]</code>, which a held text does not have."},
              {"in": "SendTests — 5 tests", "where": "tests/test_sms_sender.py:29–51", "impact": "test"}],
  "tags": ["AC1", "AC3"]},
 "b99f22bc0c": {"title": "Night text is held", "does": ["…"], "tags": ["AC1"], "covers": ["bf957549f2"]}}
```

- **title** (required), **why** (1–2 lines, optional), **does** (2–4 bullets), **examples** (below), **tags** (ids from `page.json` requirements), **covers** (test chunks: the code chunk keys they prove; the block folds under the first one).
- **examples** — required when the chunk's **In** bar shows a new or changed function or method (`collect` adds `"examples": []` and `_needs_examples` to those skeleton entries). One to three, each `{"call", "returns", "src", "given"?, "note"?}`:
  - **call**: the call with real argument values, for example `is_quiet_time(2026-11-18 03:30 UTC, "America/Chicago")`. Name the function, so the reader can match it to the code.
  - **returns**: the exact value it returned; for `None`, say so and put the side effect in **note**. An exception: `raises KeyError`.
  - **src**: `test`, `run`, or `reading` (shown as a badge).
  - **given** (optional): the inputs or state too long for the call line (`msg = {…}; clock = 21:30 Chicago`).
  - **note** (optional, may hold HTML): one short line — what to notice.
  - Pick the cases that teach: the normal one, the edge or the branch the ticket is about, and a bug when you found one. Do not repeat an example in **does**.
  - When no example helps (only a docstring or a log line changed), write `"no_example": "<short reason>"` instead; the page shows it.
- **used_by** — required with **examples** (`collect` adds `"used_by": []` and `_usages_found`, the `git grep -w` hits for each name, to those skeleton entries). One entry per place that uses the changed code, written out in place — the page never links to the code. Each `{"in", "where", "impact", "line"?, "note"?}`:
  - **in**: the caller (`ReminderJob.nudge_customer()`), or a group of tests (`SendTests — 5 tests`).
  - **where**: file and line(s) as plain text (`notify_service/jobs/reminder.py:27–28`).
  - **impact**: `breaks` (needs a fix), `changes` (behaves differently), `same` (no change for it), `new` (a call added in this change), or `test`.
  - **line** (optional): the calling line(s), plain text; **note** (optional, may hold HTML): what the change means for this caller.
  - Keep the hits that really call it; drop false ones (another class's `send()`). Group the tests in one entry; more than 6 entries warns.
  - When nothing uses it yet, write `"no_usages": "<short reason>"` (for example "No caller yet: plan step 4 adds the job").
  - Constants and classes may have **used_by** too (optional).
- Text may hold simple HTML: `<code>`, `<b>` ([no active HTML](#no-active-html)). **call**, **returns**, **given**, and the **used_by** fields **in**, **where**, and **line** are plain text (escaped). Keys starting with `_` in the skeleton are hints; you can leave or drop them.

## `page.json`

```json
{"key": "PROJ-123", "version": "v1.3-20261118-0945", "previous_label": "L2",
 "sets": {"committed": "Committed", "uncommitted": "Not committed"},
 "order": ["path/read/first.py", "path/read/second.py"],
 "prompt_summary": "<p>One line on what changed in the prompt text.</p>",
 "requirements": [{"id": "AC1", "short": "3–5 words", "text": "The full AC text."},
                  {"id": "NFR1", "short": "…", "text": "…"},
                  {"id": "RV1", "short": "…", "text": "Review: finding 1 of zeratul-L1.md."}]}
```

- **order:** the reading order of files; other files follow by kind (code, prompt, config, doc).
- **requirements:** ids `AC<n>`, `NFR<n>`, `RV<n>` get the labels "AC n", "NFR n", "Review #n"; any other id shows as written (or give `label`).

## `content.html` building blocks

The template (`template.html`) carries the styles and scripts. Write plain HTML with these classes:

| Need | Markup |
|------|--------|
| Eyebrow and stamp | `<div class="eyebrow"><span>repo · branch · as of <sha> · loop n</span><span class="stamp" id="stamp">{{VERSION}}</span></div>` |
| Main point | `<div class="rule-box"><span class="lbl">…</span><span class="txt">…</span></div>` |
| Tiles | `<div class="tiles"><div class="tile"><div class="k">…</div><div class="v">…</div></div></div>` |
| Section | `<section id="…"><div class="sec-head"><h2>…</h2><p>…</p></div>…</section>` |
| Boxes | `<div class="grid2"><div class="box"><h3>…</h3><ul>…</ul></div></div>` |
| Term popup | `<span class="tip" tabindex="0">term<span class="tk-card"><span class="ti">term</span>one or two lines</span></span>` |
| Ticket card | `<a class="tk" href="<tracker link of KEY>" target="_blank" rel="noopener">KEY<span class="tk-card">…</span></a>` (data from the tracker, see `pages.md`) |
| Diagram | `<figure class="fig">` with a `.figbar` (buttons `data-z="in"`, `"out"`, `"reset"`, `"fs"`, and `.btn.close` with `data-z="close"`), a `.figview` holding one `<svg viewBox=…>`, and a `.legend`. Zoom, pan, pinch, and fullscreen work by themselves. |
| Before → after | `<div class="ba"><div class="bf"><div class="k">Before</div>…</div><div class="af"><div class="k">After</div>…</div></div>` |
| Change card (its id: [Card ids](#card-ids)) | `<article class="change" id="c1"><div class="ch-head"><div class="ch-top"><span class="ch-id">1</span><h3>…</h3><span class="chip c">Committed</span><span class="chip risk-h">high risk</span><span class="acc"><b>AC 1</b></span></div><span class="ch-file">paths</span></div><div class="ch-body">…</div></article>` |
| Why / What | `<div class="wwhy"><div><div class="k">Why</div><p>…</p></div><div><div class="k">What</div><p>…</p></div></div>` |
| Method table | `<div class="tbl"><table>` with columns Method · Example input · Returns · Source; source badge `<span class="src t">test</span>`, `<span class="src">run</span>`, `<span class="src">reading</span>` |
| What to check | `<div class="check"><div class="k">What to check</div><ul>…</ul></div>` |
| Link to code | `<a class="see" href="#k-<chunk key>">See the code →</a>` (links stay inside the page: never link to another team page) |
| Review tip | `<div class="tips"><div class="tip-c"><h3><span class="chip risk-h">high</span> …</h3><p>…</p></div></div>` |
| Chips | `chip c` committed · `chip u` not committed · `chip new` · `chip risk-h` / `risk-m` / `risk-l` · tags `acc`, `acc nfr`, `acc rv` |

`{{VERSION}}` anywhere in `content.html` becomes the version from `page.json`. The footer (built from which commits, and the stamp) is added for you.

A placeholder in shown code, for example a diff of a template, stays as written.

## Card ids

A reader's comment is kept by card id, so an id must never come to mean another card.

- **A new card gets the next unused number**, wherever it sits on the page: `c5` may come third. Never renumber.
- **The number the reader sees** (`ch-id`) follows the reading order: 1, 2, 3 …
- **A split** keeps the id on the main part; the other part gets a new id. **A merge** keeps one id and retires the other.
- **A removed card's id is retired.** The same card, with the same title, may come back under it.
- **Before each new version**, copy `chunks.json` to `chunks-prev.json` and `cards.json` to `cards-prev.json`, and pass `--previous`. Render reads `cards-prev.json` from the same folder.
- **Render stops** on a missing, repeated, or badly formed id (`c` and a number), on a removed card's id used for a different card, and on a known title that moved to another id. **It warns** when a known id has a new title: fine for a reworded title, wrong for a different card. With no `cards-prev.json`, as on the first render, it goes on and warns that ids were not compared.

## Comments

The template adds an **Ask or comment** box to every change card and every code block, and a bar that sends all comments at once. Write no comment markup yourself.

- Comments stay on the reader's device until sent, per ticket key. A comment holds at most 3,000 bytes, so it always fits one message (4,096 bytes); one press sends as many whole comments as fit.
- Text still being typed is kept in that tab, and comes back after a reload or a new version.
- The message names each comment's block and id, and the version it was written on when that is not the version it is sent from.
- A code block's id follows its changed lines. When a loop changes them, or a card is removed, an unsent comment moves to the bar, marked as not in this version. That is expected.
- The page needs the `comments` capability (`pages.md` § Comments on a page).

## No active HTML

The page can post as the reader, so nothing in your notes or sections may run. Render stops on these, and names the card or block:

- a script, frame, object, embed, base, form, or meta tag;
- a tag whose content a browser reads as plain text: `style`, `title`, `textarea`, `xmp`, `noscript`, `noembed`, `noframes`, `plaintext`. To name an SVG, use `aria-label`, not `<title>`;
- any `on…` attribute, and a `javascript:` address;
- an unescaped `<` inside a tag, for example in an attribute.

Escape what you quote from the code: `&lt;script&gt;`.
