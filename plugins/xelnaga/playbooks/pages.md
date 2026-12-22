# Playbook: pages

How to build and publish a private page (a Claude Artifact) the reader can understand and act on. Every member that publishes a page reads this. Raynor's skill § **Pages** keeps the list of pages: their titles, files, owners, readers, and the rules for each page (one owner, no links between pages, internal or shared, calm pages, ID tooltips, sections per run). This playbook does not repeat those rules.

## Build a page

1. **Load the built-in skills first.** `artifact-design` always: it holds the page contract (title, layout, theme tokens, light and dark mode, libraries, phone width, size). Add `artifact-diagramming` for diagrams, `dataviz` for charts and KPI tiles, and `artifact-capabilities` when the page needs comments, shared state, or live data. Follow the user's own artifact instructions too.
2. **Write the source file** in the ticket folder (`workspace.md`) under the file name from Raynor's skill § **Pages**. Supporting files (images, a second page) go next to it. The source stays local and git-excluded.
3. **Set the version stamp** (below) and run the [pre-publish checklist](#pre-publish-checklist).
4. **Publish** with the Artifact tool. The page title is the name from the Pages table, the same in `<title>`. First publish: give an `icon` and a one-sentence `description`.
5. **Report the link** to Raynor in your report, with the live version.

## One file, one link

- Publishing the same file path again updates the same page and keeps its link. **Never change the path for an update.**
- A session that takes over a page it did not publish first reads it (Artifact `read` with its link), builds on what comes back, and publishes with that `url`.
- Publish only the pages your task names. When another result would read better as a page, offer it in one line; do not publish it on your own.
- Pages start private. Sharing the link is the user's choice; never suggest posting it anywhere.

## Comments on a page

Open Actions and Code Changes send what the user writes to the session that **published** the page. For that the page needs the `comments` capability, in its full form: `{"comments": {}}`.

- **Declare it with what the artifact tool offers:** its own declare step, or a `capabilities` value on the publish. Follow the tool's current instructions.
- **A published page can gain it later:** declare it first, then publish the version that uses it. The link stays the same.
- **Later publishes keep it.** Check that it is still declared after you take a page over.
- Without it the page still works: it offers **Copy all** instead of sending.

## Content

- **Main point first:** what the page is for and the key result, in the first lines.
- **Short, not missing:** cut filler, repetition, and obvious points. Keep every fact, decision, number, caveat, and next step the reader needs. Fold detail into expandable sections instead of deleting it.
- Prefer tables, short lists, and visuals to long paragraphs. Plain English.
- **Same facts as the source:** numbers and statements match the report the page is built from. Add nothing the source does not say.
- **Interactive views** only when they help the reader: search or filters for a long list, tabs for alternatives or audiences, step-through for a flow, before / after toggles, click a node to highlight its links, expandable details. The main points stay visible without any click.

## Version stamp

Every page shows its own version, so readers and commenters can name the exact version they mean.

- **Format:** `v<major>.<minor>-<yyyymmdd>-<hhmm>`, for example `v1.2-20261109-1308`. The author's local date and time, 24-hour.
- **New page:** `v1.0` with the current date and time.
- **Every publish bumps it**, with the current date and time:
  - **minor** (`v1.2` → `v1.3`) for any change, even one word;
  - **major** (`v1.x` → `v2.0`) when the page is reworked (new audience, purpose, or structure) or the user asks.
- **One source:** keep it in one `<meta name="artifact-version" content="v1.2-20261109-1308">` near the top, and fill the visible stamp from it with a few lines of script. Also write the version as plain text inside the stamp element, so it shows before the script runs.
- **Visible:** small, muted, monospace text near the top (beside the title or eyebrow), readable in light and dark mode and at phone width. No label beyond the version itself.
- **Name it** when you report a publish or answer a comment: "live in v1.3-20261109-1412".

The plan stamp is a different thing: show it exactly as the plan file has it (`plan.md`).

## Ticket keys and hover cards

Every ticket key in the page text (`PROJ-123`, `GH-42`) is a link to the tracker (`tracker.md` § Links on pages): `https://<tracker.jira.site>/browse/<KEY>` for Jira, the issue URL for GitHub. A `NO-TICKET-…` key is plain text.

It also shows a small card on hover, on keyboard focus, and on the first tap on a touch screen (the second tap opens the link). Keep the card short:

- the key and a status chip (Jira status; GitHub open / closed)
- the title
- short facts: type, assignee, date
- one line on why the ticket matters for this page
- an **Open in Jira** or **Open on GitHub** link

**Read each ticket's data from the tracker first** (`tracker.md` § Reading a ticket); never guess it. A ticket you cannot read gets a plain link and no card. Keep the card data once in the page, as a small map by key.

## Diagrams

Draw diagrams as inline SVG (`artifact-diagramming`) and charts per `dataviz`. Add a flow diagram when the page explains a process, a data flow, a call order, or dependencies across three or more parts; skip it when a short list says the same. One concern per diagram.

**Zoom, pan, and fullscreen on every diagram** (charts use hover tooltips instead):

- Visible **+**, **−**, **Reset**, and **Fullscreen** buttons, reachable by keyboard.
- Pinch to zoom and drag to pan. Ctrl/⌘ + wheel zooms; a plain wheel scrolls the page, so the diagram never traps the scroll. In fullscreen, the plain wheel zooms.
- **Reset** fits the whole diagram in its box again.
- Fullscreen uses the browser's fullscreen mode. Fall back to a full-page overlay with a **Close** button when the browser blocks it, or when fullscreen has not started after about 400 ms (some embedded views ignore the request without an error).
- When a figure holds more than one `<svg>` (legend swatches, icons), the zoom code targets the diagram's own `<svg>`, not the first one.

**Text fits its shape:** size each shape to its text with padding and wrap long labels. Text never spills out, gets clipped, or ends in "…". No label covers another label, a line, or an arrowhead. Check at phone width and at 100 % zoom.

**Arrows are clear:**

- One meaning per line style and colour, with a legend when the diagram uses more than one.
- Label an arrow when its meaning is not obvious from the two shapes ("calls", "publishes", "reads").
- Arrowheads stay visible at the target's edge, never under a shape. Route lines around shapes and text; keep crossings few.
- Every arrow has one clear start and one clear end.

## Ready to post

When a page has open questions for people, give each person a ready message with a **Copy** button. On the **Open Actions** page the builder does it inside the one list: each open question for a person outside the team has its message in its card, and the filter on a person offers **One message for all** their items, so a person gets one message with everything. Other pages add a **Ready to post** section: one message per person. The format follows `tracker.type`:

| `tracker.type` | Message |
|----------------|---------|
| `jira` | A Jira comment that starts with an @mention of the person |
| `github` | A GitHub comment that starts with `@<login>` — only a real login read from the tracker |
| `text` | Plain text that starts with the person's name |

- Friendly and collaborative. Short context for each question, then the question.
- Offer a short call when the questions need discussion.
- Ticket keys stay plain text inside the message, so copied text stays clean.
- This text leaves the team: no team or member names, no team "we" (team.md § Outside the team, no team names).

## Privacy

- No secrets, tokens, keys, passwords, or env values, not even masked samples of real ones. Name config keys only (`config.md`).
- No customer personal data (names, phone numbers, emails, addresses) unless the page needs it; mask what it does not need.
- No real production records copied in full; summarise or scrub them.

## Pre-publish checklist

- [ ] `artifact-design` was loaded and its contract holds: the title from the Pages table, light and dark mode, phone width, no horizontal scroll.
- [ ] The main point is at the top; no filler; nothing the reader needs was cut.
- [ ] Numbers and facts match the source; nothing added.
- [ ] Every diagram has zoom, pan, Reset, and Fullscreen; no text overflows or overlaps; every arrow is clear, with a legend when styles differ.
- [ ] Every ticket key links to the tracker and shows its card; the card data came from the tracker.
- [ ] Open questions for people have their ready messages (Open Actions: in the card and **Copy all** per person; other pages: a **Ready to post** section) in the format of `tracker.type`, with no team names.
- [ ] No secrets and no unneeded personal data.
- [ ] The same file path as the last publish, so the link stays the same.
- [ ] The version stamp is bumped (minor, or major for a rework), shows the current date and time, and is visible near the top.
