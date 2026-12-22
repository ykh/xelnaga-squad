#!/usr/bin/env python3
"""Build the Code Changes - <KEY> page from the real diffs.

  collect  Read the committed and uncommitted diffs of each repository, split
           them into chunks, find each chunk's scope (Python AST, else the
           nearest definition or Markdown heading), and write chunks.json and
           notes-skeleton.json.
  render   Join chunks.json, notes.json, page.json and content.html into the
           page, check that every changed line appears exactly once, that change
           cards keep their ids, and that the page holds no active HTML, and
           write cards.json (every card id ever used) beside the page.

Formats: FORMAT.md next to this file. Standard library only. Never edits a
repository: it only runs read-only git commands.
"""
import argparse
import ast
import datetime
import hashlib
import html
import json
import os
import re
import subprocess
import sys
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
E = html.escape

# ---------------------------------------------------------------- git helpers


def run(repo, args, ok=(0,)):
    p = subprocess.run(['git', '-c', 'core.quotePath=false', *args], cwd=repo,
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if p.returncode not in ok:
        sys.exit(f'git {" ".join(args)} failed in {repo}: {p.stderr.strip()}')
    return p.stdout, p.returncode


def show(repo, rev, path):
    out, rc = run(repo, ['show', f'{rev}:{path}'], ok=(0, 128))
    return out if rc == 0 else None


def read_work(repo, path):
    try:
        with open(os.path.join(repo, path), encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return None

# ---------------------------------------------------------------- diff parsing


HUNK = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@ ?(.*)$')


def parse_diff(text):
    """Return a list of files: {old, new, status, binary, hunks:[{ctx, rows}]}.

    Each row is [sign, old_no, new_no, text] with sign '+', '-' or ' '.
    """
    files, cur, left = [], None, None
    for ln in text.split('\n'):
        if left and cur is not None:
            sign = ln[:1] if ln else ' '
            if sign == '\\':
                continue
            h = cur['hunks'][-1]
            if sign == '+':
                h['rows'].append(['+', None, h['n'], ln[1:]]); h['n'] += 1; left[1] -= 1
            elif sign == '-':
                h['rows'].append(['-', h['o'], None, ln[1:]]); h['o'] += 1; left[0] -= 1
            else:
                h['rows'].append([' ', h['o'], h['n'], ln[1:]]); h['o'] += 1; h['n'] += 1
                left[0] -= 1; left[1] -= 1
            if left[0] <= 0 and left[1] <= 0:
                left = None
            continue
        if ln.startswith('diff --git '):
            m = re.match(r'diff --git a/(.*) b/(.*)$', ln)
            cur = {'old': m.group(1), 'new': m.group(2), 'status': 'modified', 'binary': False, 'hunks': []}
            files.append(cur)
            continue
        if cur is None:
            continue
        m = HUNK.match(ln)
        if m:
            o, ol, n, nl = int(m.group(1)), int(m.group(2) or 1), int(m.group(3)), int(m.group(4) or 1)
            cur['hunks'].append({'ctx': m.group(5).strip(), 'o': o, 'n': n, 'rows': []})
            left = [ol, nl]
            if ol == 0 and nl == 0:
                left = None
        elif ln.startswith('new file mode'):
            cur['status'] = 'added'
        elif ln.startswith('deleted file mode'):
            cur['status'] = 'deleted'
        elif ln.startswith('rename from '):
            cur['old'] = ln[len('rename from '):]; cur['status'] = 'renamed'
        elif ln.startswith('rename to '):
            cur['new'] = ln[len('rename to '):]
        elif ln.startswith('--- '):
            p = ln[4:].rstrip('\t')
            if p != '/dev/null':
                cur['old'] = p[2:] if p.startswith('a/') else p
        elif ln.startswith('+++ '):
            p = ln[4:].rstrip('\t')
            if p != '/dev/null':
                cur['new'] = p[2:] if p.startswith('b/') else p
        elif ln.startswith('Binary files'):
            cur['binary'] = True
    return files

# ---------------------------------------------------------------- file kinds and scopes


def kind_of(path):
    p = path.lower()
    name = os.path.basename(p)
    if re.search(r'(^|/)tests?/|(^|/)test_[^/]*$|_test\.\w+$|\.(spec|test)\.\w+$|(^|/)conftest\.py$', p):
        return 'test'
    if 'prompt' in p:
        return 'prompt'
    if name.endswith(('.md', '.rst', '.txt', '.adoc')):
        return 'doc'
    if name.endswith(('.yaml', '.yml', '.toml', '.ini', '.cfg', '.json', '.env.example')) or name in ('dockerfile', 'makefile'):
        return 'config'
    return 'code'


DEF = re.compile(r'^\s*(?:async\s+def\s|def\s|class\s|(?:export\s+)?(?:default\s+)?(?:async\s+)?function\b|func\s)')
DEC = re.compile(r'^\s*@\w')
NAME = re.compile(r'^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:def|class|function|func)\s+(?:\([^)]*\)\s*)?([A-Za-z_$][\w$]*)')
MDH = re.compile(r'^#{1,6}\s')


class Versions:
    """Loads file text for a version: ('rev', <sha>) or ('work', None)."""

    def __init__(self, repo):
        self.repo, self.cache = repo, {}

    def text(self, ver, path):
        k = (ver, path)
        if k not in self.cache:
            self.cache[k] = read_work(self.repo, path) if ver[0] == 'work' else show(self.repo, ver[1], path)
        return self.cache[k]

    def spans(self, ver, path):
        k = ('spans', ver, path)
        if k in self.cache:
            return self.cache[k]
        txt = self.text(ver, path) or ''
        spans = []
        if path.endswith('.py'):
            try:
                tree = ast.parse(txt)

                def walk(node, prefix):
                    for c in ast.iter_child_nodes(node):
                        if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                            name = prefix + c.name
                            start = min([c.lineno] + [d.lineno for d in c.decorator_list])
                            spans.append((start, c.end_lineno, name, 'class' if isinstance(c, ast.ClassDef) else 'def'))
                            walk(c, name + '.')
                walk(tree, '')
                for c in tree.body:
                    if isinstance(c, (ast.Assign, ast.AnnAssign)):
                        tg = c.targets[0] if isinstance(c, ast.Assign) else c.target
                        if isinstance(tg, ast.Name):
                            kind = 'alias' if isinstance(getattr(c, 'value', None), ast.Name) else 'const'
                            spans.append((c.lineno, c.end_lineno, tg.id, kind))
                    if isinstance(c, (ast.Import, ast.ImportFrom)):
                        spans.append((c.lineno, c.end_lineno, 'imports', 'imports'))
            except SyntaxError:
                spans = None
        else:
            spans = None
        if spans is None:  # other languages: nearest definition line, open end
            spans = []
            for i, line in enumerate(txt.split('\n'), 1):
                m = NAME.match(line)
                if m:
                    spans.append((i, None, m.group(1), 'class' if re.search(r'\bclass\s', line) else 'def'))
        self.cache[k] = spans
        return spans

    def scope_at(self, ver, path, line):
        if path.lower().endswith(('.md', '.rst', '.adoc')):
            lines = (self.text(ver, path) or '').split('\n')
            for i in range(min(line, len(lines)) - 1, -1, -1):
                if MDH.match(lines[i]):
                    return ('md', lines[i].lstrip('#').strip(), None, None)
            return ('md', 'top of file', None, None)
        spans = self.spans(ver, path)
        best = None
        for s, e, n, k in spans:
            if k in ('def', 'class') and s <= line and (e is None or line <= e) and (best is None or s >= best[0]):
                best = (s, e, n, k)
        if best and best[1] is None:  # open-ended span: the nearest definition above
            return (best[3], best[2], best[0], None)
        if best:
            return (best[3], best[2], best[0], best[1])
        for s, e, n, k in spans:
            if k in ('const', 'alias', 'imports') and e and (s <= line <= e or (k != 'imports' and 0 < s - line <= 2)):
                return (k, n, s, e)
        return ('module', 'module level', None, None)

    def has(self, ver, path, name):
        return any(n == name for _, _, n, _ in self.spans(ver, path))

    def span_of(self, ver, path, name):
        for s, e, n, _ in self.spans(ver, path):
            if n == name:
                return (s, e)
        return None


def split_hunk(rows, markdown):
    """Split a hunk at definition starts (or headings) and merge context-only pieces."""
    while rows and rows[-1][0] == ' ' and not rows[-1][3].strip():
        rows = rows[:-1]
    pat = MDH if markdown else DEF
    parts = [[]]
    for r in rows:
        cur = parts[-1]
        starts = pat.match(r[3]) or (not markdown and DEC.match(r[3]))
        after_dec = cur and DEC.match(cur[-1][3]) and not markdown
        replacing = cur and cur[-1][0] == '-' and r[0] == '+'  # a removal right before an addition is one change
        changed = [x for x in cur if x[0] != ' ' and x[3].strip()]
        first = next((i for i, x in enumerate(cur) if x[0] != ' '), None)
        header_only = (changed and all(pat.match(x[3]) or DEC.match(x[3]) for x in changed)
                       and all(x[0] != ' ' for x in cur[first:]))  # a lone "class X:" line right before its first member
        if starts and not after_dec and not replacing and not header_only and any(x[0] != ' ' for x in cur):
            parts.append([])
        parts[-1].append(r)

    def meaningful(p):  # has a changed line that is not blank
        return any(x[0] != ' ' and x[3].strip() for x in p)
    if not any(meaningful(p) for p in parts):
        return [sum(parts, [])]
    out, pending = [], []
    for p in parts:  # context-only or blank-only pieces join the next piece (or the last one)
        if not meaningful(p):
            pending.extend(p)
            continue
        out.append(pending + p)
        pending = []
    if pending:
        out[-1].extend(pending)
    return out


def scope_list(vs, rows, path, old_ver, new_ver):
    """The 'In' bar: the definitions the changed lines sit in."""
    seen, items = set(), []
    for t, o, n, txt in rows:
        if t == ' ' or not txt.strip():
            continue
        ver, line = (new_ver, n) if t == '+' else (old_ver, o)
        sc = vs.scope_at(ver, path, line)
        if (sc[0], sc[1]) in seen:
            continue
        seen.add((sc[0], sc[1]))
        items.append((sc, ver))

    def status(kind, name, ver):
        if kind in ('md', 'module', 'imports'):
            return None
        if ver == new_ver and not vs.has(old_ver, path, name):
            return 'new'
        if ver == old_ver and not vs.has(new_ver, path, name):
            return 'removed'
        return 'changed'

    info = [(sc, status(sc[0], sc[1], ver), ver) for sc, ver in items]
    names = [sc[1] for sc, _, _ in info]
    keep = []
    for sc, st, ver in info:
        name = sc[1]
        parent = next((p for p in names if p != name and name.startswith(p + '.')), None)
        if parent and next(x for y, x, _ in info if y[1] == parent) == 'new':
            continue  # the whole parent is new: show the parent only
        if st == 'changed' and any(c.startswith(name + '.') for c in names):
            continue  # a container that only holds a changed member: show the member
        span = vs.span_of(new_ver if st != 'removed' else old_ver, path, name) if sc[0] not in ('md', 'module') else None
        keep.append({'kind': sc[0], 'name': name, 'status': st,
                     'start': span[0] if span else None, 'end': span[1] if span else None,
                     'side': 'old' if st == 'removed' else 'new'})
    return keep


def chunk_key(path, rows, used):
    h = hashlib.sha1((path + '\n' + '\n'.join(r[0] + r[3] for r in rows if r[0] != ' ')).encode()).hexdigest()[:10]
    k, i = h, 2
    while k in used:
        k, i = f'{h}-{i}', i + 1
    used.add(k)
    return k


def numstat(repo, args):
    out, _ = run(repo, ['diff', '--numstat', *args])
    a = d = 0
    for ln in out.splitlines():
        x, y, _ = ln.split('\t', 2)
        if x != '-':
            a += int(x); d += int(y)
    return a, d


def collect(args):
    os.makedirs(args.out, exist_ok=True)
    chunks, repos, used = [], [], set()
    totals = {'committed': [0, 0], 'uncommitted': [0, 0]}
    multi = len(args.repo) > 1
    for spec in args.repo:
        path, _, target = spec.partition(':')
        path = os.path.abspath(path)
        target = target or args.target
        name = os.path.basename(path.rstrip('/'))
        head = run(path, ['rev-parse', 'HEAD'])[0].strip()
        mb = run(path, ['merge-base', target, 'HEAD'])[0].strip()
        branch = run(path, ['rev-parse', '--abbrev-ref', 'HEAD'])[0].strip()
        log = run(path, ['log', '--format=%h %s', f'{mb}..HEAD'])[0].strip().splitlines()
        repos.append({'name': name, 'path': path, 'target': target, 'branch': branch,
                      'merge_base': mb, 'head': head, 'commits': log})
        vs = Versions(path)
        diff_args = ['--no-color', '--no-ext-diff', '-U3', '--find-renames']
        sets = [('committed', run(path, ['diff', *diff_args, mb, 'HEAD'])[0], ('rev', mb), ('rev', head))]
        un = run(path, ['diff', *diff_args, 'HEAD'])[0]
        untracked = [p for p in run(path, ['ls-files', '--others', '--exclude-standard'])[0].splitlines() if p]
        if not args.no_untracked:
            for p in untracked:
                un += run(path, ['diff', '--no-index', *diff_args, '--', '/dev/null', p], ok=(0, 1))[0]
        sets.append(('uncommitted', un, ('rev', head), ('work', None)))
        a, d = numstat(path, [mb, 'HEAD']); totals['committed'][0] += a; totals['committed'][1] += d
        a, d = numstat(path, ['HEAD']); totals['uncommitted'][0] += a; totals['uncommitted'][1] += d
        if not args.no_untracked:
            for p in untracked:
                txt = read_work(path, p)
                if txt is not None and '\0' not in txt:
                    totals['uncommitted'][0] += txt.count('\n') + (0 if txt.endswith('\n') or not txt else 1)
        for set_name, text, old_ver, new_ver in sets:
            for f in parse_diff(text):
                shown = (name + '/' if multi else '') + f['new']
                kind = kind_of(f['new'])
                if f['binary'] or not f['hunks']:
                    chunks.append({'key': chunk_key(shown, [['~', 0, 0, f['status']]], used), 'set': set_name,
                                   'repo': name, 'file': shown, 'path': f['new'], 'old_path': f['old'],
                                   'file_status': f['status'], 'kind': kind, 'binary': f['binary'],
                                   'hunk': 0, 'rows': [], 'adds': 0, 'dels': 0, 'scope': []})
                    continue
                for hi, h in enumerate(f['hunks']):
                    md = f['new'].lower().endswith(('.md', '.rst', '.adoc'))
                    for part in split_hunk(h['rows'], md):
                        rows = part
                        sc = scope_list_paths(vs, rows, f, old_ver, new_ver)
                        if not sc and h['ctx']:
                            m = NAME.match(h['ctx'])
                            sc = [{'kind': 'def', 'name': m.group(1) if m else h['ctx'][:60], 'status': None,
                                   'start': None, 'end': None, 'side': 'new'}]
                        chunks.append({'key': chunk_key(shown, rows, used), 'set': set_name, 'repo': name,
                                       'file': shown, 'path': f['new'], 'old_path': f['old'],
                                       'file_status': f['status'], 'kind': kind, 'binary': False, 'hunk': hi,
                                       'rows': rows, 'adds': sum(r[0] == '+' for r in rows),
                                       'dels': sum(r[0] == '-' for r in rows), 'scope': sc})
    data = {'generated': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), 'repos': repos,
            'totals': totals, 'chunks': chunks}
    with open(os.path.join(args.out, 'chunks.json'), 'w') as f:
        json.dump(data, f, indent=1)
    old = {}
    if args.notes and os.path.exists(args.notes):
        old = json.load(open(args.notes))
    skel, new_keys = {}, 0
    for c in chunks:
        if c['key'] in old:
            skel[c['key']] = old[c['key']]
            continue
        new_keys += 1
        preview = [r[0] + r[3] for r in c['rows'] if r[0] != ' '][:4]
        need = needs_examples(c)
        hints = usage_hints(c, repos, multi) if need else []
        skel[c['key']] = {'_file': c['file'], '_set': c['set'], '_kind': c['kind'],
                          '_in': ', '.join(s['name'] for s in c['scope']), '_preview': preview,
                          **({'_needs_examples': need} if need else {}),
                          **({'_usages_found': hints} if need else {}),
                          'title': '', 'why': '', 'does': [], 'tags': [],
                          **({'examples': [], 'used_by': []} if need else {}),
                          **({'covers': []} if c['kind'] == 'test' else {})}
    with open(os.path.join(args.out, 'notes-skeleton.json'), 'w') as f:
        json.dump(skel, f, indent=1)
    print(f'{len(chunks)} chunks in {len(repos)} repo(s); {new_keys} need a note; '
          f'committed +{totals["committed"][0]}/-{totals["committed"][1]}, '
          f'uncommitted +{totals["uncommitted"][0]}/-{totals["uncommitted"][1]}')


def scope_list_paths(vs, rows, f, old_ver, new_ver):
    """scope_list, with the old path for '-' lines of a renamed file."""
    if f['old'] == f['new']:
        return scope_list(vs, rows, f['new'], old_ver, new_ver)

    class Two:  # route old-version lookups to the old path
        def scope_at(self, ver, path, line):
            return vs.scope_at(ver, f['old'] if ver == old_ver else f['new'], line)

        def has(self, ver, path, name):
            return vs.has(ver, f['old'] if ver == old_ver else f['new'], name)

        def span_of(self, ver, path, name):
            return vs.span_of(ver, f['old'] if ver == old_ver else f['new'], name)
    return scope_list(Two(), rows, f['new'], old_ver, new_ver)

# ---------------------------------------------------------------- render


SET_LABEL = {'committed': 'Committed', 'uncommitted': 'Not committed'}
KIND_RANK = {'code': 0, 'prompt': 1, 'config': 2, 'doc': 3, 'test': 4}


def req_label(r):
    if r.get('label'):
        return r['label']
    m = re.match(r'^(AC|NFR|RV)(\d+)$', r['id'])
    if not m:
        return r['id']
    return {'AC': 'AC ', 'NFR': 'NFR ', 'RV': 'Review #'}[m.group(1)] + m.group(2)


def scope_html(scope):
    out = []
    for s in scope:
        if s['kind'] == 'md':
            out.append(f'<span class="sc-i sc-md">§ {E(s["name"])}</span>')
        elif s['kind'] in ('module', 'imports'):
            out.append(f'<span class="sc-i sc-n">{E(s["name"])}</span>')
        else:
            label = E(s['name']) + ('()' if s['kind'] == 'def' else '')
            pre = {'def': '', 'class': 'class ', 'const': 'constant ', 'alias': 'alias '}.get(s['kind'], '')
            st = f' <span class="sc-s {s["status"]}">{s["status"]}</span>' if s.get('status') else ''
            rng = ''
            if s.get('start'):
                where = ' (old file)' if s.get('side') == 'old' else ''
                rng = (f' <span class="sc-l">lines {s["start"]}–{s["end"]}{where}</span>' if s.get('end') and s['end'] != s['start']
                       else f' <span class="sc-l">line {s["start"]}{where}</span>')
            out.append(f'<span class="sc-i">{pre}<code>{label}</code>{st}{rng}</span>')
    return '<div class="cw-scope"><span class="sc-k">In</span>' + ''.join(out) + '</div>' if out else ''


def code_html(c):
    if c['binary'] or not c['rows']:
        return f'<div class="cw-left"><div class="cw-empty">{"Binary file" if c["binary"] else ("Empty file" if c["file_status"] == "added" else "No text change")} ({E(c["file_status"])})</div></div>'
    rows = []
    for t, o, n, txt in c['rows']:
        cls = {'+': 'a', '-': 'd', ' ': 'x'}[t]
        rows.append(f'<tr class="{cls}"><td class="lo">{o or ""}</td><td class="ln">{n or ""}</td>'
                    f'<td class="sg">{"" if t == " " else t}</td><td class="tx">{E(txt) or " "}</td></tr>')
    return ('<div class="cw-left">' + scope_html(c['scope']) + '<div class="cw-code"><table class="cw-t">'
            + ''.join(rows) + '</table></div></div>')


SRC = {'test': 'test', 'run': 'run', 'reading': 'reading'}


def needs_examples(c):
    """Names of the new or changed functions and methods in a code chunk.

    Each of them needs at least one example call with its return value on the page.
    """
    if c['kind'] != 'code':
        return []
    return [s['name'] for s in c['scope'] if s['kind'] == 'def' and s['status'] in ('new', 'changed', None)]


USE = {'breaks': ('needs a fix', 'u-b'), 'changes': ('behaves differently', 'u-c'),
       'same': ('no change for it', 'u-s'), 'new': ('new in this change', 'u-n'), 'test': ('test', 'u-t')}


def usage_hints(c, repos, multi):
    """Lines that may call the chunk's new or changed functions: a search hint for the note writer.

    Uses `git grep -w` on the working tree (untracked files too). A hint only: the writer
    keeps the real callers and drops false hits (for example another class's send()).
    """
    if multi:
        rname, _, _ = c['file'].partition('/')
        repo = next((r for r in repos if r['name'] == rname), None)
    else:
        repo = repos[0]
    if not repo:
        return []
    hits = []
    for name in needs_examples(c):
        parts = name.split('.')
        short = parts[-1]
        if short == '__init__' and len(parts) > 1:
            short = parts[-2]  # building the class calls __init__
        elif short.startswith('__'):
            continue
        out, _ = run(repo['path'], ['grep', '-n', '-w', '--untracked', '-e', short], ok=(0, 1))
        for line in out.splitlines():
            path, _, rest = line.partition(':')
            num, _, text = rest.partition(':')
            code = text.strip()
            if code.startswith(('def ', 'class ', 'async def ', '#', '"""', 'from ', 'import ')) or (short[0].islower() and short + '(' not in code):
                continue
            hits.append(f'{name} ← {path}:{num}: {code[:120]}')
            if len(hits) >= 15 * len(needs_examples(c)):
                break
    return hits


def used_by_html(note):
    """The Used by block: every place that uses the changed code, written out in place."""
    rows = []
    for u in note.get('used_by') or []:
        label, cls = USE.get(u.get('impact', 'same'), USE['same'])
        line = f'<code class="ub-line">{E(u["line"])}</code>' if u.get('line') else ''
        rows.append(f'<li class="ub"><div class="ub-h"><span class="ub-i {cls}">{label}</span>'
                    f'<b>{E(u.get("in", ""))}</b><span class="ub-w">{E(u["where"])}</span></div>{line}'
                    + (f'<div class="ub-n">{u["note"]}</div>' if u.get('note') else '') + '</li>')
    if rows:
        code_n = sum(1 for u in note['used_by'] if u.get('impact') != 'test')
        test_n = len(rows) - code_n
        count = ' · '.join(x for x in (f'{code_n} in code' if code_n else '', f'{test_n} in tests' if test_n else '') if x)
        return f'<div class="cw-ub"><div class="cw-k">Used by <span class="ub-c">{count}</span></div><ul>{"".join(rows)}</ul></div>'
    if note.get('no_usages'):
        return f'<div class="cw-ub"><div class="cw-k">Used by</div><div class="ub-none">{note["no_usages"]}</div></div>'
    return ''


def examples_html(note):
    """The Example block of a note: given values, the call, and what it returns."""
    out = []
    for e in note.get('examples') or []:
        given = f'<div class="ex-g"><span class="ex-l">Given</span><code>{E(e["given"])}</code></div>' if e.get('given') else ''
        src = e.get('src', 'reading')
        out.append(f'<div class="ex">{given}<div class="ex-c"><span class="ex-l">Call</span><code>{E(e["call"])}</code></div>'
                   f'<div class="ex-r"><span class="ex-l">Returns</span><code>{E(e["returns"])}</code>'
                   f'<span class="src{" t" if src == "test" else ""}" title="Where this example comes from">{SRC[src]}</span></div>'
                   + (f'<div class="ex-n">{e["note"]}</div>' if e.get('note') else '') + '</div>')
    if out:
        return '<div class="cw-ex"><div class="cw-k">Example' + ('s' if len(out) > 1 else '') + '</div>' + ''.join(out) + '</div>'
    if note.get('no_example'):
        return f'<div class="cw-ex"><div class="ex-none"><b>No example:</b> {note["no_example"]}</div></div>'
    return ''


def note_html(c, note, reqs, new_since):
    tags = note.get('tags') or []
    chips = ''.join(f'<span class="acc{" rv" if t.startswith("RV") else (" nfr" if t.startswith("NFR") else "")}" '
                    f'title="{E(reqs[t]["text"])}"><b>{E(req_label(reqs[t]))}</b> {E(reqs[t].get("short", ""))}</span>'
                    for t in tags)
    tag_html = f'<div class="cw-ac"><span class="k">Ticket</span>{chips}</div>' if chips else ''
    why = f'<div class="cw-why"><div class="k">Why</div><p>{note["why"]}</p></div>' if note.get('why') else ''
    does = ''.join(f'<li>{p}</li>' for p in note.get('does') or [] if p)
    lbl = '<div class="cw-k">What the code does</div>' if does and (why or tag_html) else ''
    new = f' <span class="chip new">New since {E(new_since)}</span>' if new_since else ''
    return (f'<aside class="cw-note"><div class="cw-nt">{note.get("title") or "(no title)"}</div>'
            f'<div class="cw-cnt"><span class="pa">+{c["adds"]}</span> <span class="pd">−{c["dels"]}</span>{new}</div>'
            + tag_html + why + lbl + (f'<ul>{does}</ul>' if does else '') + examples_html(note) + used_by_html(note) + '</aside>')


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


CARD_ID = re.compile(r'c[1-9][0-9]{0,5}')  # the page keeps comments only under ids of this form
ACTIVE_TAGS = {'script', 'iframe', 'frame', 'frameset', 'object', 'embed', 'applet', 'base', 'form', 'meta',
               # a browser reads what is inside these as plain text, so a tag can start where this parser sees none
               'style', 'title', 'textarea', 'xmp', 'noscript', 'noembed', 'noframes', 'plaintext'}
TEXT_ATTRS = {'title', 'alt', 'class', 'id'}  # shown or matched, never followed as an address


class ContentScan(HTMLParser):
    """Find the change cards and any active HTML in the page's content.

    A page with comments can post as the reader, so a script that slips in
    through a note or a section could too.

    Attributes:
        cards: One {id, title} per change card, in page order; id may be None.
        active: One line per piece of active HTML, with the card, block or
            section it is in.
    """

    def __init__(self, where='the top of the page'):
        super().__init__()
        self.cards, self.active = [], []
        self.where, self.in_title = where, False

    def scan(self, text):
        """Read the whole text and return self."""
        self.feed(text)
        # feed() keeps back a tag or comment that never ends; a browser would run it into the page's own HTML
        if re.match(r'<[a-zA-Z/!?]', self.rawdata):
            self.active.append(f'a tag or comment that never ends in {self.where}: {self.rawdata[:60]!r}')
        self.close()

        return self

    def handle_starttag(self, tag, attrs):
        """Note where we are, start a card, and report a tag or attribute that can run code."""
        first = {}
        for name, value in attrs:  # a browser keeps the first of two equal attributes
            first.setdefault(name, value or '')
        classes, id_ = first.get('class', '').split(), first.get('id')
        if 'change' in classes:
            self.cards.append({'id': id_, 'title': ''})
            self.where = f'card {id_ or "without an id"}'
        elif id_ and (tag == 'section' or 'cw-row' in classes):
            self.where = f'{"block" if "cw-row" in classes else "section"} {id_}'
        if tag == 'h3' and self.cards and self.where.startswith('card') and not self.cards[-1]['title']:
            self.in_title = True

        if tag in ACTIVE_TAGS:
            self.active.append(f'<{tag}> in {self.where}')
        if '<' in self.get_starttag_text()[1:]:  # a browser may start another tag there
            self.active.append(f'an unescaped < inside <{tag}> in {self.where}')
        for name, value in attrs:
            address = re.sub(r'[\x00-\x20]', '', value or '').lower()  # a browser ignores these in an address
            if name.startswith('on') and len(name) > 2:
                self.active.append(f'{name}= on <{tag}> in {self.where}')
            elif 'javascript:' in address and name not in TEXT_ATTRS and not name.startswith(('aria-', 'data-')):
                self.active.append(f'a javascript: address in {name}= on <{tag}> in {self.where}')

    def handle_endtag(self, tag):
        """Close a card's title, or the card."""
        if tag == 'h3':
            self.in_title = False
        elif tag == 'article':
            self.where = 'the text after a card'

    def handle_data(self, data):
        """Collect the title of the current card."""
        if self.in_title:
            self.cards[-1]['title'] += data

    def handle_comment(self, data):
        """Check a comment's text too: a browser can end a comment earlier than this parser does."""
        self.active += ContentScan(f'a comment in {self.where}').scan(data).active

    unknown_decl = handle_comment


def check_cards(cards, prev):
    """Compare the page's change cards with the last published ones.

    A reader's comment is kept by card id, so an id must never come to mean another card.

    Args:
        cards: The {id, title} list from ContentScan.
        prev: The last cards.json, {id: {title, on_page}}; empty when there is none.

    Returns:
        (record, errors, warnings). The record is the new cards.json: every id
        ever used with its last title, and whether it is on this page.
    """
    errors, warns, now = [], [], {}
    for card in cards:
        id_, title = card['id'], ' '.join(card['title'].split())
        if not id_:
            errors.append(f'change card "{title}" has no id')
        elif not CARD_ID.fullmatch(id_):
            errors.append(f'change card id "{id_}" must be c and a number, for example c4')
        elif not title:
            errors.append(f'change card {id_} has no <h3> title')
        elif id_ in now:
            errors.append(f'change card id {id_} is used twice')
        else:
            now[id_] = title

    for id_, title in now.items():
        old = prev.get(id_)
        if old and old['title'] == title:
            continue
        same = [o for o in prev if prev[o]['title'] == title]
        if same and not any(now.get(o) == title for o in same):  # else two cards share the title
            errors.append(f'change card "{title}" was {same[0]} and is now {id_}: keep its id')
        elif old and not old['on_page']:
            errors.append(f'change card id {id_} belonged to the removed card "{old["title"]}": '
                          f'give "{title}" the next unused number')
        elif old:
            warns.append(f'{id_}: the card title changed from "{old["title"]}" to "{title}"; '
                         'a different card needs a new id')

    record = {i: {'title': c['title'], 'on_page': False} for i, c in prev.items()}
    record.update({i: {'title': t, 'on_page': True} for i, t in now.items()})

    return dict(sorted(record.items(), key=lambda x: int(x[0][1:]))), errors, warns


def previous_cards(args):
    """Load cards-prev.json from beside the --previous file.

    Returns:
        (cards, warnings); no cards and a warning when there is nothing to compare with,
        as on the first render.
    """
    beside = args.previous or args.out
    path = os.path.join(os.path.dirname(os.path.abspath(beside)), 'cards-prev.json')
    if not os.path.exists(path):
        return {}, [f'card ids not compared with the last version: no {path}']
    if not args.previous:
        return {}, ['card ids not compared with the last version: pass --previous']
    with open(path, encoding='utf-8') as f:
        return json.load(f), []


def render(args):
    data = json.load(open(args.chunks))
    notes = json.load(open(args.notes))
    page = json.load(open(args.page))
    content = open(args.content).read()
    prev = set()
    if args.previous:
        prev = {c['key'] for c in json.load(open(args.previous))['chunks']}
    prev_label = page.get('previous_label', 'last update')
    reqs = {r['id']: r for r in page.get('requirements', [])}
    chunks = data['chunks']
    by_key = {c['key']: c for c in chunks}
    errors, warns = [], []
    for c in chunks:
        n = notes.get(c['key'])
        if not n or not n.get('title'):
            errors.append(f'missing note: {c["key"]} ({c["file"]}, {c["set"]})')
            continue
        for t in n.get('tags') or []:
            if t not in reqs:
                errors.append(f'unknown tag {t} in note {c["key"]}')
        for k in n.get('covers') or []:
            if k not in by_key:
                errors.append(f'note {c["key"]} covers unknown key {k}')
        need, exs = needs_examples(c), n.get('examples') or []
        if need and not exs and not n.get('no_example'):
            errors.append(f'note {c["key"]}: {", ".join(need)} needs an example call and return value '
                          f'(or "no_example" with a reason)')
        ubs = n.get('used_by') or []
        if need and not ubs and not n.get('no_usages'):
            errors.append(f'note {c["key"]}: {", ".join(need)} needs "used_by" (where the changed code is used) '
                          f'or "no_usages" with a reason')
        for u in ubs:
            if not u.get('where') or not u.get('in'):
                errors.append(f'note {c["key"]}: every "used_by" entry needs "where" and "in"')
            if u.get('impact', 'same') not in USE:
                errors.append(f'note {c["key"]}: used_by impact must be breaks, changes, same, new, or test')
        if len(ubs) > 6:
            warns.append(f'{c["key"]}: more than 6 usages: group the tests in one entry')
        for e in exs:
            if not e.get('call') or not e.get('returns'):
                errors.append(f'note {c["key"]}: every example needs "call" and "returns"')
            if e.get('src', 'reading') not in SRC:
                errors.append(f'note {c["key"]}: example src must be test, run, or reading')
        for name in need:
            short = name.split('.')[-1]
            if exs and not short.startswith('__') and not any(short in (e.get('call') or '') for e in exs):
                warns.append(f'{c["key"]}: no example calls {name}')
        if len(exs) > 3:
            warns.append(f'{c["key"]}: more than 3 examples')
        if len(n.get('does') or []) > 4:
            warns.append(f'{c["key"]}: more than 4 bullets')
        if len(re.sub('<[^>]+>', '', n.get('why') or '')) > 240:
            warns.append(f'{c["key"]}: "why" longer than 2 lines')
    if errors:
        sys.exit('render stopped:\n  ' + '\n  '.join(errors))

    # tests go under the first code chunk they cover; the rest go to "Test code"
    under, loose = {}, []
    for c in chunks:
        cov = [k for k in notes[c['key']].get('covers') or [] if by_key[k]['kind'] != 'test']
        if c['kind'] == 'test' and cov:
            under.setdefault(cov[0], []).append(c)
        elif c['kind'] == 'test':
            loose.append(c)
    order = {f: i for i, f in enumerate(page.get('order', []))}
    set_rank = {'committed': 0, 'uncommitted': 1}
    groups = {}
    for c in chunks:
        if c['kind'] == 'test':
            continue
        groups.setdefault((c['set'], c['file']), []).append(c)
    first_seen = {}
    for i, c in enumerate(chunks):
        first_seen.setdefault(c['file'], i)
    gkeys = sorted(groups, key=lambda g: (order.get(g[1], 10**6), KIND_RANK[groups[g][0]['kind']], first_seen[g[1]], set_rank[g[0]]))

    rendered = {'committed': [0, 0], 'uncommitted': [0, 0]}
    seen_rows = set()

    def row(c, nested=False):
        rendered[c['set']][0] += c['adds']; rendered[c['set']][1] += c['dels']
        for r in c['rows']:
            if r[0] != ' ':
                ident = (c['set'], c['file'], r[0], r[1], r[2])
                if ident in seen_rows:
                    errors.append(f'line shown twice: {ident}')
                seen_rows.add(ident)
        ns = prev_label if prev and c['key'] not in prev else None
        tests = ''
        if not nested and c['key'] in under:
            ts = under[c['key']]
            body = ''.join(f'<div class="cw-sub" data-g="{t["set"]}"><span class="mono">{E(t["file"])}</span>{set_chip(t["set"])}</div>' + row(t, True) for t in ts)
            a = sum(t['adds'] for t in ts); d = sum(t['dels'] for t in ts)
            tests = (f'<details class="cw-tst"><summary>Tests for this change <span class="cnt">{len(ts)} block{"s" if len(ts) > 1 else ""} · '
                     f'<span class="pa">+{a}</span> <span class="pd">−{d}</span></span></summary><div>{body}</div></details>')
        return (f'<div class="cw-row" id="k-{c["key"]}">{code_html(c)}{note_html(c, notes[c["key"]], reqs, ns)}</div>{tests}')

    def set_chip(s):
        return f'<span class="chip {"c" if s == "committed" else "u"}">{E(page.get("sets", SET_LABEL).get(s, s))}</span>'

    def group(set_, file, cs):
        a = sum(c['adds'] for c in cs); d = sum(c['dels'] for c in cs)
        st = cs[0]['file_status']
        stc = f'<span class="chip fs">{E(st)}</span>' if st != 'modified' else ''
        return (f'<div class="cw-group" data-g="{set_}" id="f-{set_[0]}-{slug(file)}"><div class="cw-file">'
                f'<span class="mono">{E(file)}</span>{set_chip(set_)}{stc}<span class="fc"><span class="pa">+{a}</span> '
                f'<span class="pd">−{d}</span></span></div>' + ''.join(row(c) for c in cs) + '</div>')

    main = ''.join(group(s, f, groups[(s, f)]) for s, f in gkeys)
    loose_html = ''
    if loose:
        lg = {}
        for c in loose:
            lg.setdefault((c['set'], c['file']), []).append(c)
        inner = ''.join(group(s, f, cs) for (s, f), cs in lg.items())
        a = sum(c['adds'] for c in loose)
        loose_html = (f'<details class="cw-tests"><summary>Other test code <span class="cnt">{len(lg)} file{"s" if len(lg) > 1 else ""} · '
                      f'<span class="pa">+{a}</span></span></summary><div>{inner}</div></details>')

    for s in ('committed', 'uncommitted'):
        want, got = data['totals'][s], rendered[s]
        if want != got:
            errors.append(f'{s}: diff has +{want[0]}/-{want[1]} but the page shows +{got[0]}/-{got[1]}')
    if errors:
        sys.exit('render stopped:\n  ' + '\n  '.join(errors))

    sets_present = [s for s in ('committed', 'uncommitted') if any(c['set'] == s for c in chunks)]
    filt = ''.join(f'<button class="tab" type="button" data-f="{s}" aria-pressed="false">{E(page.get("sets", SET_LABEL).get(s, s))} '
                   f'<span class="cnt">+{data["totals"][s][0]} −{data["totals"][s][1]}</span></button>' for s in sets_present)
    prompt_files = sorted({(c['set'], c['file']) for c in chunks if c['kind'] == 'prompt'})
    prompt_box = ''
    if prompt_files:
        links = ''.join(f'<li><a href="#f-{s[0]}-{slug(f)}">{E(f)}</a> {set_chip(s)}</li>' for s, f in prompt_files)
        prompt_box = (f'<div class="prompt-box"><div class="k">Prompt text changed</div>{page.get("prompt_summary", "")}'
                      f'<ul>{links}</ul></div>')
    key_html = ''
    if reqs:
        groups_r = {}
        for r in page['requirements']:
            groups_r.setdefault(re.match(r'^[A-Z]+', r['id']).group(0) if re.match(r'^[A-Z]+', r['id']) else 'Other', []).append(r)
        names = {'AC': 'Acceptance criteria', 'NFR': 'Non-functional requirements', 'RV': 'Review items'}
        body = ''.join(f'<div class="h">{names.get(g, g)}</div><ol>' + ''.join(
            f'<li><b>{E(req_label(r))}</b> {E(r["text"])}</li>' for r in rs) + '</ol>' for g, rs in groups_r.items())
        key_html = f'<details class="ackey"><summary>Ticket key: what the tags mean</summary><div>{body}</div></details>'
    section = (f'<section id="code"><div class="sec-head"><h2>The Code, Line by Line</h2>'
               f'<p>Every changed line, next to a short note: what it does, why, and which ticket item it serves. '
               f'Built from the real diffs at {E(data["generated"])}.</p></div>'
               + prompt_box + key_html +
               f'<div class="cw-tools" role="group" aria-label="Filter the code"><button class="tab" type="button" data-f="all" aria-pressed="true">All</button>'
               f'{filt}<span class="sp"></span><button class="btn" type="button" id="codefs" aria-label="Show the code section fullscreen">Fullscreen</button></div>'
               + main + loose_html + '</section>')

    if '<!--CODE-SECTION-->' not in content:
        sys.exit('content.html has no <!--CODE-SECTION--> marker')
    version = E(page['version'])
    content = content.replace('{{VERSION}}', version).replace('<!--CODE-SECTION-->', section)
    found = ContentScan().scan(content)
    prev_cards, prev_warns = previous_cards(args)
    cards, card_errors, card_warns = check_cards(found.cards, prev_cards)
    errors += [f'active HTML is not allowed: {x}' for x in found.active] + card_errors
    warns += prev_warns + card_warns
    if errors:
        sys.exit('render stopped:\n  ' + '\n  '.join(errors))

    with open(os.path.join(HERE, 'template.html'), encoding='utf-8') as f:
        tpl = f.read()
    built = '; '.join(f'{r["name"]} {r["branch"]} @ {r["head"][:8]} (base {r["target"]} {r["merge_base"][:8]})' for r in data['repos'])
    values = {'CONTENT': content, 'TITLE': E(f'Code Changes - {page["key"]}'), 'BUILT': E(built), 'VERSION': version,
              'DATA': json.dumps({'key': page['key']}).replace('<', '\\u003c')}
    # one pass, so a diff that shows one of these placeholders stays as written
    out = re.sub(r'\{\{(' + '|'.join(values) + r')\}\}', lambda m: values[m.group(1)], tpl)
    with open(args.out, 'w', encoding='utf-8') as f:
        f.write(out)
    with open(os.path.join(os.path.dirname(os.path.abspath(args.out)), 'cards.json'), 'w', encoding='utf-8') as f:
        json.dump(cards, f, indent=1, ensure_ascii=False)
    shown = {s: rendered[s] for s in sets_present}
    print(f'ok: {args.out} · {len(chunks)} chunks · every changed line shown once {shown}')
    for w in warns:
        print('warn:', w)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('collect', help='read the diffs and write chunks.json')
    c.add_argument('--repo', action='append', required=True, help='repository path, optionally PATH:TARGET (repeat for each repository)')
    c.add_argument('--target', default='main', help='target branch for the committed set (default main)')
    c.add_argument('--out', required=True, help='folder for chunks.json and notes-skeleton.json')
    c.add_argument('--notes', help='existing notes.json; notes of unchanged chunks carry over into the skeleton')
    c.add_argument('--no-untracked', action='store_true', help='leave untracked files out of the uncommitted set')
    r = sub.add_parser('render', help='build the page')
    r.add_argument('--chunks', required=True)
    r.add_argument('--notes', required=True)
    r.add_argument('--page', required=True)
    r.add_argument('--content', required=True, help='hand-written sections with a <!--CODE-SECTION--> marker')
    r.add_argument('--previous', help='chunks.json of the last published version, for "New since" badges; '
                   'cards-prev.json beside it is used to check the card ids')
    r.add_argument('--out', required=True)
    a = ap.parse_args()
    collect(a) if a.cmd == 'collect' else render(a)


if __name__ == '__main__':
    main()
