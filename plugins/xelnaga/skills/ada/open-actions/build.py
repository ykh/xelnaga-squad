#!/usr/bin/env python3
"""Build the Open Actions page from one JSON data file.

Usage:
    python3 build.py --data actions-page.json --out actions-page.html

The data format is in FORMAT.md next to this file. The builder checks the data
first and stops on any error, so a broken page is never written. It prints
warnings for things a person should look at, and the counts of the page.
Standard library only; it reads two files and writes one.
"""
import argparse
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TYPES = {'ask', 'check', 'follow', 'do', 'run'}
STATUSES = {'open', 'waiting', 'watching', 'done', 'dropped'}
LIVE = {'open', 'waiting', 'watching'}
BLOCKS = re.compile(r'^Blocks (plan|loop \d+|PR|deploy|release|eval)$')
VERSION = re.compile(r'^v\d+\.\d+-\d{8}-\d{4}$')
ID = re.compile(r'^[QA]\d{1,3}$')
KINDS = {'code', 'prompt', 'config'}
FROM = {'sketch', 'branch'}
TEAM_WORDS = re.compile(r'\b(Xelnaga|Xel|[TPDQCMEA]-(Raynor|Horner|Tychus|Nova|Zeratul|Ada|Artanis|Izsha)|Raynor|Horner|Tychus|Nova|Zeratul|Artanis|Izsha)\b'
                        r'|\b(we|our team|the team)\b', re.I)
# Long text (context, why, example) knows paragraphs, "- " bullets, one sub-bullet level, and `code`.
RICH_FIELDS = ('context', 'why', 'example')
RICH_MAX = 1500
FIRST_SENTENCE_MAX = 200
UNKNOWN_MARKUP = (
    (re.compile(r'^\s*#{1,6}\s'), 'a "#" heading'),
    (re.compile(r'^\s*\|.*\|\s*$'), 'a table row'),
    (re.compile(r'^\s*[*+]\s'), 'a "*" or "+" bullet (use "- ")'),
    (re.compile(r'^\s*\d+[.)]\s'), 'a numbered list (use "- ")'),
    (re.compile(r'^( {4,}|\t)\s*- '), 'a third bullet level (two levels at most)'),
    (re.compile(r'\*\*[^*]+\*\*|__[^_]+__'), 'bold'),
    (re.compile(r'\[[^\]]+\]\([^)]+\)'), 'a link'),
)


def first_sentence(text):
    """Return what copied messages take from `context`: the first sentence of its first paragraph.

    Mirrors `oneLine()` in template.html: bullet marks and backticks are removed first.
    """
    paragraph = re.split(r'\n[ \t]*\n', text)[0]
    lines = [re.sub(r'^\s*- ', '', line).strip() for line in paragraph.split('\n')]
    flat = ' '.join(line for line in lines if line).replace('`', '')
    m = re.match(r'.*?[.!?](?=\s|$)', flat)

    return m.group(0) if m else flat


def check_rich(a, where, warn):
    """Warn about long text and about markup the template does not render."""
    for k in RICH_FIELDS:
        text = a.get(k)
        if not isinstance(text, str):
            continue
        if len(text) > RICH_MAX:
            warn.append(f'{where}: "{k}" is {len(text)} characters; keep it under {RICH_MAX} (move detail to the card fields or a source note)')
        found = ['a code block'] if '```' in text else []
        for line in text.split('\n'):
            line = re.sub(r'`[^`\n]+`', 'code', line)  # `__init__` or `a|b` inside code is fine
            for pattern, name in UNKNOWN_MARKUP:
                if pattern.search(line) and name not in found:
                    found.append(name)
        if found:
            warn.append(f'{where}: "{k}" has {", ".join(found)}; the page shows only paragraphs, "- " bullets, sub-bullets and `code`')
    if isinstance(a.get('context'), str):
        first = first_sentence(a['context'])
        if len(first) > FIRST_SENTENCE_MAX:
            warn.append(f'{where}: the first sentence of "context" is {len(first)} characters; copied messages use it, keep it under {FIRST_SENTENCE_MAX}')


def check_change(c, where, err, warn):
    """Check one change preview: {note, from, files: [{path, kind, diff}]}; files [] means no change."""
    if not isinstance(c, dict) or not isinstance(c.get('note'), str) or not c['note'].strip():
        err.append(f'{where}: a change needs "note" (one sentence on what changes, or why nothing does)')
        return
    files = c.get('files')
    if not isinstance(files, list):
        err.append(f'{where}: a change needs "files" (a list; [] when nothing changes)')
        return
    if files and c.get('from') not in FROM:
        err.append(f'{where}: a change with files needs "from": "sketch" (not written yet) or "branch" (the real diff)')
    if len(files) > 3:
        warn.append(f'{where}: {len(files)} files in a preview; show the 3 that matter, the rest is on Code Changes')
    for f in files:
        if not isinstance(f, dict) or not f.get('path') or f.get('kind') not in KINDS or not isinstance(f.get('diff'), str) or not f['diff'].strip():
            err.append(f'{where}: each file is {{"path", "kind": code|prompt|config, "diff"}}')
            continue
        lines = f['diff'].split('\n')
        bad = [l for l in lines if l and not (l[0] in '+- ' or l.startswith('@@'))]
        if bad:
            err.append(f'{where}: {f["path"]}: diff lines start with "+", "-", " " or "@@" (found "{bad[0][:40]}")')
        if len(lines) > 20:
            warn.append(f'{where}: {f["path"]}: {len(lines)} diff lines; keep a preview to the lines that show the change')


XKINDS = {'points', 'compare', 'table', 'flow', 'note'}
TONES = {'good', 'bad', 'neutral'}
NOTE_TONES = {'info', 'warn'}


def _text(v):
    """True for a non-empty string."""
    return isinstance(v, str) and bool(v.strip())


def _index(v):
    """True for an int that is not a bool (JSON true would pass isinstance(int))."""
    return isinstance(v, int) and not isinstance(v, bool)


def check_explain(x, where, err, warn):
    """Check one "explain": {tldr, blocks: [...]}; see FORMAT.md for each block kind."""
    if not isinstance(x, dict):
        err.append(f'{where}: "explain" is {{"tldr": "...", "blocks": [...]}}')
        return
    if not _text(x.get('tldr')):
        err.append(f'{where}: "explain" needs "tldr" (one plain sentence)')
    elif len(x['tldr']) > 200:
        warn.append(f'{where}: the tldr is {len(x["tldr"])} characters; keep it to one short sentence')
    blocks = x.get('blocks', [])
    if not isinstance(blocks, list):
        err.append(f'{where}: "explain.blocks" is a list')
        return
    if len(blocks) > 3:
        warn.append(f'{where}: {len(blocks)} explain blocks; 3 at most keep a card quick to read')
    for n, b in enumerate(blocks, 1):
        w = f'{where} explain block {n}'
        if not isinstance(b, dict) or b.get('kind') not in XKINDS:
            err.append(f'{w}: "kind" must be one of {sorted(XKINDS)}')
            continue
        if 'title' in b and not _text(b['title']):
            err.append(f'{w}: "title" is empty')
        k = b['kind']
        if k == 'points':
            items = b.get('items')
            if not (isinstance(items, list) and items and all(
                    isinstance(p, list) and len(p) == 2 and all(_text(v) for v in p) for p in items)):
                err.append(f'{w}: points needs "items": [[term, plain meaning], …]')
            elif len(items) > 6:
                warn.append(f'{w}: {len(items)} points; keep the ones that matter')
        elif k == 'compare':
            sides = b.get('sides')
            if not (isinstance(sides, list) and len(sides) == 2):
                err.append(f'{w}: compare needs exactly 2 "sides"')
                continue
            for sd in sides:
                lines = sd.get('lines') if isinstance(sd, dict) else None
                if not (isinstance(sd, dict) and _text(sd.get('title')) and sd.get('tone', 'neutral') in TONES
                        and isinstance(lines, list) and lines and all(_text(l) for l in lines)):
                    err.append(f'{w}: each side is {{"title", "tone": good|bad|neutral, "lines": ["…"]}}')
                elif len(lines) > 4:
                    warn.append(f'{w}: a side has {len(lines)} lines; 4 at most')
        elif k == 'table':
            cols, rows = b.get('cols'), b.get('rows')
            if not (isinstance(cols, list) and 2 <= len(cols) <= 5 and all(_text(c) for c in cols)):
                err.append(f'{w}: table needs "cols": 2 to 5 column names')
                continue
            if not (isinstance(rows, list) and rows and all(
                    isinstance(r, list) and len(r) == len(cols) and all(isinstance(c, str) for c in r) for r in rows)):
                err.append(f'{w}: table needs "rows": lists of {len(cols)} text cells')
            elif len(rows) > 6:
                warn.append(f'{w}: {len(rows)} table rows; 6 at most')
            if 'hi' in b and not (_index(b['hi']) and 0 <= b['hi'] < len(cols)):
                err.append(f'{w}: "hi" is the 0-based index of the column to highlight')
        elif k == 'flow':
            lanes = b.get('lanes')
            if not (isinstance(lanes, list) and 1 <= len(lanes) <= 3):
                err.append(f'{w}: flow needs "lanes": 1 to 3 lanes')
                continue
            for ln in lanes:
                steps = ln.get('steps') if isinstance(ln, dict) else None
                if not (isinstance(steps, list) and 2 <= len(steps) <= 5 and all(
                        isinstance(s, dict) and _text(s.get('label')) and ('cap' not in s or _text(s['cap']))
                        and s.get('tone', 'neutral') in TONES for s in steps)):
                    err.append(f'{w}: each lane has "steps": 2 to 5 of {{"label", "cap"?, "tone"?: good|bad|neutral}}')
                    continue
                if 'name' in ln and not _text(ln['name']):
                    err.append(f'{w}: a lane "name" is empty')
                brk = ln.get('brk')
                if brk is not None and not (isinstance(brk, dict) and _index(brk.get('after'))
                                            and 0 <= brk['after'] < len(steps) - 1 and _text(brk.get('text'))):
                    err.append(f'{w}: "brk" is {{"after": <step index, 0-based, not the last>, "text": "what is lost"}}')
        elif k == 'note':
            if b.get('tone') not in NOTE_TONES or not _text(b.get('text')):
                err.append(f'{w}: note is {{"tone": info|warn, "text"}}')


def check(d):
    """Return (errors, warnings) for the page data."""
    err, warn = [], []

    def need(obj, keys, where):
        for k in keys:
            if not isinstance(obj.get(k), str) or not obj.get(k).strip():
                err.append(f'{where}: "{k}" is missing or empty')

    need(d, ['key', 'title', 'topic', 'headline', 'updated', 'version'], 'page')
    if isinstance(d.get('version'), str) and not VERSION.match(d['version']):
        err.append(f'page: version "{d["version"]}" is not v<major>.<minor>-<yyyymmdd>-<hhmm>')

    people = d.get('people') or {}
    # pages written before the "user" key: one hint to rename, not an alias, so the build still fails
    old_key = 'CTO' in people and 'user' not in people
    if old_key:
        err.append('people: rename "CTO" to "user" (the key, its group, and every who)')
    elif 'user' not in people:
        err.append('people: the "user" entry is missing (the user, labelled "<title> (you)")')
    for k, p in people.items():
        need(p, ['label', 'short', 'group'], f'people.{k}')
        if old_key and k == 'CTO':
            continue
        if p.get('group') not in ('user', 'Team') and not p.get('at'):
            err.append(f'people.{k}: a person outside the team needs "at" (the @mention)')

    sections = d.get('sections') or []
    sec_ids = [s.get('id') for s in sections]
    if len(set(sec_ids)) != len(sec_ids):
        err.append('sections: ids repeat')
    if sum(1 for s in sections if s.get('current')) != 1:
        err.append('sections: exactly one section must have "current": true')
    for s in sections:
        need(s, ['id', 'title', 'rail', 'when'], f'section {s.get("id")}')

    actions = d.get('actions') or []
    seen = set()
    copied_to = None  # the first outside person who gets a message from this page
    for a in actions:
        i = a.get('id', '?')
        where = f'action {i}'
        if not isinstance(i, str) or not ID.match(i):
            err.append(f'{where}: id must be Q<n> (a question) or A<n> (any other action)')
        if i in seen:
            err.append(f'{where}: the id is used twice')
        seen.add(i)
        t = a.get('type')
        if t not in TYPES:
            err.append(f'{where}: type "{t}" is not one of {sorted(TYPES)}')
        elif (t == 'ask') != str(i).startswith('Q'):
            err.append(f'{where}: questions (type ask) use Q<n>; every other type uses A<n>')
        if a.get('status') not in STATUSES:
            err.append(f'{where}: status "{a.get("status")}" is not one of {sorted(STATUSES)}')
        if a.get('sec') not in sec_ids:
            err.append(f'{where}: section "{a.get("sec")}" does not exist')
        if a.get('who') not in people:
            err.append(f'{where}: who "{a.get("who")}" is not in people')
        need(a, ['text', 'context', 'why', 'raised'], where)
        if 'example' in a and (not isinstance(a['example'], str) or not a['example'].strip()):
            err.append(f'{where}: "example" is one non-empty string (light markup allowed), or left out')
        check_rich(a, where, warn)
        if not a.get('history'):
            err.append(f'{where}: "history" needs at least one [time, event] line')
        if a.get('blocks') and not BLOCKS.match(a['blocks']):
            err.append(f'{where}: blocks "{a["blocks"]}" must be "Blocks plan|loop <n>|PR|deploy|release|eval"')
        opts = a.get('options') or []
        for o in opts:
            if not (isinstance(o, list) and len(o) in (3, 4) and isinstance(o[2], bool)):
                err.append(f'{where}: each option is [label, trade-off, recommended true/false, change]')
            elif len(o) == 4:
                check_change(o[3], f'{where} option "{o[0]}"', err, warn)
        if 'change' in a:
            check_change(a['change'], where, err, warn)
        if 'explain' in a:
            check_explain(a['explain'], where, err, warn)
        live = a.get('status') in LIVE
        if live:
            # the user sees what each choice changes in the code, prompts and config
            if opts and a.get('type') in ('ask', 'check'):
                if not all(isinstance(o, list) and len(o) == 4 for o in opts):
                    err.append(f'{where}: every option of an open {a.get("type")} needs its change preview (4th item)')
            elif 'change' not in a:
                err.append(f'{where}: an open action needs "change" (what it changes; files [] when nothing)')
        if live:
            row = a.get('row') or {}
            need(row, ['verb', 'line', 'meta', 'approve'], where + ' row')
            if a.get('status') == 'waiting' and not a.get('since'):
                err.append(f'{where}: a waiting action needs "since"')
            if a.get('status') == 'watching' and not (a.get('last') and a.get('again')):
                err.append(f'{where}: a watched action needs "last" and "again"')
            if t == 'ask' and not a.get('rec'):
                err.append(f'{where}: an open question needs "rec" (your recommendation)')
            if t == 'check' and not a.get('need'):
                err.append(f'{where}: an open check needs "need" (what you need from them)')
            if a.get('planned') and a.get('status') != 'open':
                err.append(f'{where}: only an open action can be "planned"')
            # text that is copied out of the page leaves the team; each message also names the page topic
            p = people.get(a.get('who'), {})
            if t in ('ask', 'check') and p.get('at'):
                copied_to = copied_to or p['at']
                for k in ('text', 'context', 'rec', 'need'):
                    m = TEAM_WORDS.search(a.get(k) or '')
                    if m:
                        err.append(f'{where}: "{k}" is copied to {p["at"]} and says "{m.group(0)}" (no team names, no team "we")')
                for o in a.get('options') or []:
                    m = TEAM_WORDS.search(' '.join(map(str, o[:2])))
                    if m:
                        err.append(f'{where}: an option is copied to {p["at"]} and says "{m.group(0)}"')
            if len(row.get('line', '')) > 140:
                warn.append(f'{where}: the row line is {len(row["line"])} characters; keep it to one short sentence')
        else:
            need(a, ['outcome', 'decided', 'when', 'topic'], where)
            if 'row' in a:
                warn.append(f'{where}: a closed action does not use "row"; it shows in History')
        if len(a.get('text', '')) > 220:
            warn.append(f'{where}: "text" is {len(a["text"])} characters')
        for ref in re.findall(r'\b[QA]\d{1,3}\b', json.dumps({k: v for k, v in a.items() if k != 'id'}, ensure_ascii=False)):
            if ref not in {x.get('id') for x in actions}:
                warn.append(f'{where}: mentions {ref}, which is not on the page (no tooltip)')
    if copied_to:
        m = TEAM_WORDS.search(d.get('topic') or '')
        if m:
            err.append(f'page: "topic" is copied to {copied_to} and says "{m.group(0)}" (no team names, no team "we")')
    return err, warn


def build(d, template):
    """Fill the template; the data goes in as JSON that cannot close its script tag."""
    data = json.dumps(d, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    note = ('    <p class="sample">Sample page with made-up data, for feedback.</p>' if d.get('sample') else '')
    out = template
    for k, v in (('{{KEY}}', html.escape(d['key'])), ('{{TICKET_TITLE}}', html.escape(d['title'])),
                 ('{{VERSION}}', html.escape(d['version'])), ('{{SAMPLE_NOTE}}', note), ('{{DATA}}', data)):
        out = out.replace(k, v)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--data', required=True, help='the page data (JSON, see FORMAT.md)')
    ap.add_argument('--out', required=True, help='the page to write, for example actions-page.html')
    ap.add_argument('--template', default=os.path.join(HERE, 'template.html'))
    args = ap.parse_args()
    with open(args.data, encoding='utf-8') as f:
        d = json.load(f)
    err, warn = check(d)
    for w in warn:
        print('warning:', w)
    if err:
        for e in err:
            print('error:', e, file=sys.stderr)
        sys.exit(f'{len(err)} error(s): nothing written')
    with open(args.template, encoding='utf-8') as f:
        page = build(d, f.read())
    with open(args.out, 'w', encoding='utf-8') as f:
        f.write(page)
    acts = d['actions']
    count = lambda s: sum(1 for a in acts if a['status'] == s)
    blocking = [a['id'] for a in acts if a['status'] in LIVE and a.get('blocks')]
    you = [a['id'] for a in acts if a['status'] in LIVE and a['who'] == 'user']
    print(f'wrote {args.out}: {len(acts)} actions · open {count("open")} · waiting {count("waiting")} · '
          f'watching {count("watching")} · done {count("done")} · dropped {count("dropped")}')
    print(f'needs you: {", ".join(you) or "none"} · blocking: {", ".join(blocking) or "none"}')


if __name__ == '__main__':
    main()
