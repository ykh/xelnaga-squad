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
TEAM_WORDS = re.compile(r'\b(Xelnaga|[TPDQCMEA]-(Raynor|Horner|Tychus|Nova|Zeratul|Ada|Artanis|Izsha)|Raynor|Horner|Tychus|Nova|Zeratul|Artanis|Izsha)\b'
                        r'|\b(we|our team|the team)\b', re.I)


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
    if 'CTO' not in people:
        err.append('people: the "CTO" entry is missing')
    for k, p in people.items():
        need(p, ['label', 'short', 'group'], f'people.{k}')
        if p.get('group') not in ('CTO', 'Team') and not p.get('at'):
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
        live = a.get('status') in LIVE
        if live:
            # the CTO sees what each choice changes in the code, prompts and config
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
            # text that is copied out of the page leaves the team
            p = people.get(a.get('who'), {})
            if t in ('ask', 'check') and p.get('at'):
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
    you = [a['id'] for a in acts if a['status'] in LIVE and a['who'] == 'CTO']
    print(f'wrote {args.out}: {len(acts)} actions · open {count("open")} · waiting {count("waiting")} · '
          f'watching {count("watching")} · done {count("done")} · dropped {count("dropped")}')
    print(f'needs the CTO: {", ".join(you) or "none"} · blocking: {", ".join(blocking) or "none"}')


if __name__ == '__main__':
    main()
