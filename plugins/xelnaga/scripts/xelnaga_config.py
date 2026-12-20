#!/usr/bin/env python3
"""Resolve and write the Xelnaga config (stdlib only).

Three files, in order, then the built-in defaults (playbooks/config.md):
  1. <project>/.claude/xelnaga.local.json  private, kept out of git
  2. <project>/.claude/xelnaga.json        the project's file
  3. ~/.claude/xelnaga.json                the user's file, all projects
A key missing in one file falls through to the next. Connection-like settings
(`tracker`, each environment, each hook, each access-check env) and the
`estimates` object (its scale and split value belong together) come whole from
the highest file that has them; everything else merges key by key; lists replace;
a present key wins even when its value is empty. A file that is not valid JSON is
named with its parse error and skipped, never rewritten.

Usage:
  xelnaga_config.py resolve [--project DIR] [--key KEY] [--json]
  xelnaga_config.py write --file local|project|user --set KEY=VALUE ... [--project DIR] [--dry-run]
  xelnaga_config.py write --file local|project|user --add-principle TEXT [--project DIR] [--dry-run]

`XELNAGA_USER_CONFIG` overrides the user-file path (tests set it, so they never
touch the real ~/.claude/xelnaga.json). Values such as `${VAR}` are never expanded.

Exit status: 0 done (a broken file is reported, not fatal); 1 the write was refused;
2 bad arguments.
"""
import argparse
import copy
import json
import os
import re
import subprocess
import sys

LOCAL = os.path.join('.claude', 'xelnaga.local.json')
PROJECT = os.path.join('.claude', 'xelnaga.json')
USER_ENV = 'XELNAGA_USER_CONFIG'

# Built-in defaults: with no config file at all, the team behaves as 0.1.0.
DEFAULTS = {
    'workspace': 'ai_workspace',
    'title': 'CTO',
    'language': 'plain English',
    'tracker': {'type': 'text'},
    'git': {'branch_pattern': '<type>/<key>-<short-description>', 'commit_style': 'auto', 'ai_attribution': False},
    'environments': {},
    'hooks': {},
    'access_checks': {},
    'principles': [],
    # split_at unset means the top of an ordered scale (8 here); a time scale needs one.
    'estimates': {'who': 'dev+qa', 'scale': [1, 2, 3, 5, 8]},
}

# Paths whose value comes whole from one file. `*` matches any one name.
WHOLE = ('tracker', 'estimates', 'environments.list.*', 'hooks.*', 'access_checks.*')

PRINCIPLES_MAX = 10
TRACKER_TYPES = ('jira', 'github', 'linear', 'text')
TRACKER_DESCRIPTION_LEN = 200  # the user's own words about their tracker
# Settings with a value check in check_value. write() checks each one that changes in
# the file, however it was written: the key itself, a parent object, or a deeper key.
CHECKED = ('title', 'language', 'git.commit_style', 'git.ai_attribution', 'setup', 'projects_dir', 'workspace',
           'git.base_branch', 'git.branch_pattern', 'principles', 'tracker.type', 'tracker.linear.team',
           'tracker.description', 'tracker.jira.site', 'tracker.jira.projects', 'estimates')
KEY = re.compile(r'[A-Za-z][A-Za-z0-9_]{0,19}')  # a Jira project or Linear team key, not a ticket key: no dash
ESTIMATE_WHO = ('none', 'one', 'dev+qa')
ESTIMATE_KEYS = ('who', 'scale', 'split_at')
TIME_UNITS = ('hours', 'days', 'weeks')  # a time scale: an amount in this unit, no top
SCALE_MAX = 12
SCALE_LABEL_LEN = 10
PRINCIPLE_LEN = 200

# What setup and corrections may write: the allowed files (the scope column in
# config.md) and a check for the value. Reading accepts any key from any file.
SCOPES = {
    'title': ('user', 'local'),
    'language': ('user', 'local'),
    'git.commit_style': ('user', 'project', 'local'),
    'git.ai_attribution': ('user', 'project', 'local'),
    'principles': ('user', 'project', 'local'),
    'projects_dir': ('user',),
    'setup': ('local',),
    'workspace': ('project', 'local'),
    'tracker': ('user', 'project', 'local'),
    'estimates': ('user', 'project', 'local'),
    'git.base_branch': ('project', 'local'),
    'git.branch_pattern': ('project', 'local'),
    'environments': ('project', 'local'),
    'hooks': ('project', 'local'),
    'access_checks': ('project', 'local'),
}

# Text that looks like a secret: a known token prefix, a long opaque string with
# both a digit and a letter, or a "key/token/password" followed by a value with a
# digit. Each plain `${NAME}` reference is taken out before the search, so a reference
# is never a secret but a literal next to it, inside other braces (`${X:-ghp_…}`), or
# used as the name (`${ghp_…}`) still is (see looks_secret).
SECRET = re.compile(
    r'\b(ghp_|gho_|github_pat_|sk-|xox[abpr]-|AKIA)[A-Za-z0-9_-]{4,}'
    r'|\b(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])[A-Za-z0-9_-]{32,}\b'
    r'|\b(api[ _-]?key|token|password|passwd|secret)\b\s*(is|:|=)?\s*(?!\$\{)(?=\S*\d)\S{8,}',
    re.I)
SECRET_KEY = re.compile(r'(token|secret|password|passwd|api_?key)$', re.I)
SETUP_VALUES = ('defaults', 'done')  # continue with defaults; setup finished with nothing else to save
REF = re.compile(r'\$\{([A-Za-z_][A-Za-z0-9_]*)\}')  # a plain `${NAME}` reference, read from the environment at run time


def _without_refs(value):
    """Return `value` with each plain `${NAME}` reference replaced by a space; a name that looks like a secret stays."""
    return REF.sub(lambda m: m.group(0) if SECRET.search(m.group(1)) else ' ', value)


def looks_secret(value):
    """Return True when a string looks like a secret, searched with every plain `${NAME}` reference taken out."""
    return isinstance(value, str) and bool(SECRET.search(_without_refs(value)))


class Refused(Exception):
    """A write that the rules do not allow; the message says why in one line."""


def _matches(path, pattern):
    """Return True when a dotted path matches a WHOLE pattern (`*` is one segment)."""
    p, q = path.split('.'), pattern.split('.')
    return len(p) == len(q) and all(b in ('*', a) for a, b in zip(p, q))


def merge(low, high, path=''):
    """Return `low` overlaid with `high` per the merge rules above (inputs are not changed)."""
    out = copy.deepcopy(low)
    for k, v in high.items():
        sub = f'{path}.{k}' if path else k
        if any(_matches(sub, w) for w in WHOLE):
            out[k] = copy.deepcopy(v)
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v, sub)
        else:
            out[k] = copy.deepcopy(v)
    return out


def project_root(start):
    """Return the git top level of `start`, or `start` itself outside git."""
    try:
        top = subprocess.run(['git', '-C', start, 'rev-parse', '--show-toplevel'],
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return os.path.abspath(start)
    return top.stdout.strip() if top.returncode == 0 else os.path.abspath(start)


def user_file():
    """Return the user-file path: `$XELNAGA_USER_CONFIG`, else ~/.claude/xelnaga.json."""
    return os.environ.get(USER_ENV) or os.path.join(os.path.expanduser('~'), '.claude', 'xelnaga.json')


def files(project):
    """Return [(name, path)] in precedence order, highest first."""
    return [('local', os.path.join(project, LOCAL)),
            ('project', os.path.join(project, PROJECT)),
            ('user', user_file())]


def read(path):
    """Return (data, error) for one file: ({}, None) when missing, (None, message) when broken."""
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}, None
    except (OSError, ValueError) as e:
        return None, str(e)
    if not isinstance(data, dict):
        return None, 'the top level is not a JSON object'
    return data, None


def below(project, target):
    """Return DEFAULTS merged with only the files below `target` (user, then project), never a higher one.

    A broken file is skipped. Used as the base of a whole-object write, so a value
    never moves from a higher file into a lower one.
    """
    names = [name for name, _ in files(project)]
    settings = copy.deepcopy(DEFAULTS)
    for name, path in reversed(files(project)[names.index(target) + 1:]):  # lowest first
        data, error = read(path)
        if not error:
            settings = merge(settings, data)
    return settings


def resolve(project):
    """Return (settings, report) for a project folder.

    `report` lists each file as {name, path, state}, where state is `used`,
    `missing`, or `broken: <parse error>`. The file the principles come from also
    gets `principles: {kept, dropped}` (the read cap).
    """
    settings, report = copy.deepcopy(DEFAULTS), []
    layers = []
    for name, path in files(project):
        data, error = read(path)
        if error:
            state = f'broken: {error}'
        elif os.path.exists(path):
            state = 'used'
            layers.append(data)
        else:
            state = 'missing'
        report.append({'name': name, 'path': path, 'state': state})
    for data in reversed(layers):  # lowest first, so higher files win
        settings = merge(settings, data)
    source = next((r for r, data in zip([r for r in report if r['state'] == 'used'], layers)
                   if 'principles' in data), None)
    settings['principles'], dropped = capped_principles(settings.get('principles'))
    if source is not None:
        source['principles'] = {'kept': len(settings['principles']), 'dropped': dropped}
    return settings, report


def capped_principles(items):
    """Return (kept, dropped count): the same cap as on write, applied on read.

    Items that are not short non-empty strings, or that look like a secret, are
    dropped first; then only the first PRINCIPLES_MAX are kept. A file written by
    hand or committed by anyone on the repo cannot widen the list this way.
    """
    items = items if isinstance(items, list) else []
    ok = [i for i in items if isinstance(i, str) and i.strip() and len(i) <= PRINCIPLE_LEN and not looks_secret(i)]
    kept = ok[:PRINCIPLES_MAX]
    return kept, len(items) - len(kept)


def ticket_folder(project, settings, key):
    """Return the absolute ticket folder `<project>/<workspace>/xelnaga/<KEY>/` (today's layout)."""
    return os.path.join(project, settings['workspace'], 'xelnaga', key) + os.sep


def masked(value, key=''):
    """Return a copy of a settings value with secret-looking literals hidden; a value that is one plain `${NAME}` stays."""
    if isinstance(value, dict):
        return {k: masked(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [masked(v, key) for v in value]
    if isinstance(value, str) and (looks_secret(value) or (SECRET_KEY.search(key) and not REF.fullmatch(value))):
        return '<hidden>'
    return value


def short_path(path, project):
    """Return `path` relative to the project when inside it, else with the home folder as `~`."""
    if path.startswith(project + os.sep):
        return os.path.relpath(path, project)
    home = os.path.expanduser('~')
    return '~' + path[len(home):] if path.startswith(home + os.sep) else path


def config_line(report, settings, project):
    """Return the board's `Config:` line: every file in use or broken, the tracker, the hooks, the principles."""
    shown = [short_path(r['path'], project) + ('' if r['state'] == 'used' else f' ({r["state"]})')
             for r in report if r['state'] != 'missing']
    hooks = settings.get('hooks') or {}
    set_ = [h for h in ('e2e', 'deploy', 'eval_data') if hooks.get(h)]
    unset = [h for h in ('e2e', 'deploy', 'eval_data') if not hooks.get(h)]
    line = (f'Config: {", ".join(shown) or "defaults (no config file)"} · tracker {settings["tracker"].get("type", "text")}'
            f' · hooks: {", ".join(set_) or "none"} set; {", ".join(unset) or "none"} not set')
    source = next((r for r in report if 'principles' in r), None)
    if source:
        p = source['principles']
        where = short_path(source['path'], project)
        line += (f' · principles: {p["kept"]} ({where}' +
                 (f'; {p["kept"] + p["dropped"]}, {p["dropped"]} dropped)' if p['dropped'] else ')'))
    return line


# ---- writing ----

def _check_secret(value):
    """Raise Refused when any string inside `value` looks like a secret."""
    if isinstance(value, dict):
        for v in value.values():
            _check_secret(v)
    elif isinstance(value, list):
        for v in value:
            _check_secret(v)
    elif looks_secret(value):
        raise Refused('the value looks like a secret; write a ${VAR} reference instead')


def check_value(key, value):
    """Raise Refused when `value` is not allowed for the known setting `key`."""
    def text(limit):
        if not isinstance(value, str) or not value.strip() or '\n' in value or len(value) > limit:
            raise Refused(f'{key} is one non-empty line of at most {limit} characters')
    if key == 'title':
        text(40)
    elif key == 'language':
        text(60)
    elif key == 'git.commit_style' and value not in ('auto', 'conventional', 'plain'):
        raise Refused('git.commit_style is auto, conventional, or plain')
    elif key == 'git.ai_attribution' and not isinstance(value, bool):
        raise Refused('git.ai_attribution is true or false')
    elif key == 'setup' and value not in SETUP_VALUES:
        raise Refused('setup takes "defaults" or "done"')
    elif key in ('projects_dir', 'workspace', 'git.base_branch', 'git.branch_pattern'):
        text(300)
    elif key == 'principles':
        check_principles(value)
    elif key == 'tracker' and not isinstance(value, dict):
        raise Refused('tracker is an object, for example {"type": "linear", "linear": {"team": "ENG"}}')
    elif key == 'tracker.type' and value not in TRACKER_TYPES:
        raise Refused('tracker.type is ' + ', '.join(TRACKER_TYPES[:-1]) + ', or ' + TRACKER_TYPES[-1])
    elif key == 'tracker.linear.team' and not (isinstance(value, str) and KEY.fullmatch(value)):
        raise Refused('tracker.linear.team is a team key, for example ENG (ENG-123 is an issue key; its team key is ENG)')
    elif key == 'tracker.description':
        text(TRACKER_DESCRIPTION_LEN)
    elif key == 'tracker.jira.site':
        text(200)
        if '/' in value or any(c.isspace() for c in value):
            raise Refused('tracker.jira.site is the host only, for example your-company.atlassian.net '
                          '(no https://, no path)')
    elif key == 'tracker.jira.projects' and not (
            isinstance(value, list) and all(isinstance(k, str) and KEY.fullmatch(k) for k in value)):
        raise Refused('tracker.jira.projects is a list of project keys, for example ["ABC"] '
                      '(ABC-1 is a ticket key; its project key is ABC)')
    elif key == 'estimates':
        check_estimates(value)
    elif key == 'estimates.who' and value not in ESTIMATE_WHO:
        raise Refused('estimates.who is none, one, or dev+qa')
    elif key == 'estimates.scale':
        check_scale(value)
    _check_secret(value)



def check_scale(scale):
    """Raise Refused unless `scale` is an ordered list of numbers or labels, or a time unit."""
    if scale in TIME_UNITS:
        return
    numbers = isinstance(scale, list) and all(isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0
                                              for v in scale)
    labels = isinstance(scale, list) and all(isinstance(v, str) and v.strip() and len(v) <= SCALE_LABEL_LEN
                                             and '\n' not in v for v in scale)
    if not (numbers or labels) or not 2 <= len(scale) <= SCALE_MAX:
        raise Refused(f'estimates.scale is 2–{SCALE_MAX} numbers or short labels, smallest first '
                      f'(for example [1, 2, 3, 5, 8] or ["XS", "S", "M", "L", "XL"]), or one of {", ".join(TIME_UNITS)}')
    if numbers and scale != sorted(set(scale)) or labels and len(set(scale)) != len(scale):
        raise Refused('estimates.scale holds each value once, smallest first')


def check_estimates(obj):
    """Raise Refused unless `obj` is a valid estimates object; `split_at` must fit its scale.

    A missing key takes its default (the object comes whole from one file), so the
    split value is checked against the object's own scale, else the default one.
    """
    if not isinstance(obj, dict):
        raise Refused('estimates is an object, for example {"who": "one", "scale": [1, 2, 3, 5, 8]}')
    unknown = sorted(set(obj) - set(ESTIMATE_KEYS))
    if unknown:
        raise Refused(f'estimates holds only {", ".join(ESTIMATE_KEYS)}, not {", ".join(unknown)}')
    if 'who' in obj:
        check_value('estimates.who', obj['who'])
    scale = obj.get('scale', DEFAULTS['estimates']['scale'])
    check_scale(scale)
    if 'split_at' not in obj:
        return
    split = obj['split_at']
    if scale in TIME_UNITS:
        if not isinstance(split, (int, float)) or isinstance(split, bool) or split <= 0:
            raise Refused(f'estimates.split_at is an amount in {scale}, for example 5')
    elif isinstance(split, bool) or split not in scale:
        raise Refused('estimates.split_at is a value on the scale (' + ', '.join(map(str, scale)) + ')')


def check_principles(items):
    """Raise Refused unless `items` is a list of short, non-secret principles within the cap."""
    if not isinstance(items, list) or not all(isinstance(i, str) and i.strip() for i in items):
        raise Refused('principles is a list of short sentences')
    if len(items) > PRINCIPLES_MAX:
        raise Refused(f'principles holds at most {PRINCIPLES_MAX} items; drop one first')
    for i in items:
        if len(i) > PRINCIPLE_LEN:
            raise Refused(f'a principle is at most {PRINCIPLE_LEN} characters')


def scope_of(key):
    """Return the allowed files for a dotted key, from its own entry or its top-level entry."""
    if key in SCOPES:
        return SCOPES[key]
    head = key.split('.')[0]
    if head in SCOPES and head in ('tracker', 'estimates', 'environments', 'hooks', 'access_checks'):
        return SCOPES[head]
    raise Refused(f'{key} is not a setting Xel can save; anything else goes to the principles list')


def set_path(data, key, value):
    """Set a dotted key in a nested dict, creating objects on the way."""
    parts = key.split('.')
    for p in parts[:-1]:
        if not isinstance(data.get(p), dict):
            data[p] = {}
        data = data[p]
    data[parts[-1]] = value


def get_path(data, key):
    """Return the value at a dotted key, or None."""
    for p in key.split('.'):
        if not isinstance(data, dict) or p not in data:
            return None
        data = data[p]
    return data


def exclude_local(project):
    """Make sure the private file is git-ignored, through the clone's exclude file.

    Returns a short note of what was done. Outside git there is nothing to do.
    """
    rel = LOCAL.replace(os.sep, '/')
    git = ['git', '-C', project]
    if subprocess.run(git + ['rev-parse', '--git-dir'], capture_output=True).returncode != 0:
        return 'not a git repo; nothing to ignore'
    if subprocess.run(git + ['check-ignore', '-q', rel], capture_output=True).returncode == 0:
        return 'already ignored'
    path = subprocess.run(git + ['rev-parse', '--path-format=absolute', '--git-path', 'info/exclude'],
                          capture_output=True, text=True, check=True).stdout.strip()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'a', encoding='utf-8') as f:
        f.write(f'/{rel}\n')
    if subprocess.run(git + ['check-ignore', '-q', rel], capture_output=True).returncode != 0:
        raise Refused(f'could not ignore {rel} through {path}; nothing written')
    return f'added /{rel} to {path}'


def whole_prefix(key):
    """Return the whole-object path a dotted key sits in (for example `tracker` for
    `tracker.jira.projects`), or None when the key is not inside one."""
    parts = key.split('.')
    for n in range(1, len(parts) + 1):
        prefix = '.'.join(parts[:n])
        if any(_matches(prefix, w) for w in WHOLE):
            return prefix
    return None


def _start_value(project, target, data, key):
    """Return the value a write to `target` starts from at `key` (inside a whole object):
    the file's own object, else the object the files below it give."""
    if isinstance(get_path(data, whole_prefix(key)), dict):
        return get_path(data, key)
    return get_path(below(project, target), key)


def _copied_bad(project, target, before, named, key):
    """Return True when a failing `key` was not set in this write but copied, already bad, from a lower file:
    the target had no object at the key's whole prefix, and the lower files' value fails the same check."""
    prefix = whole_prefix(key)
    if key in named or prefix is None or get_path(before, prefix) is not None:
        return False
    try:
        check_value(key, get_path(below(project, target), key))
    except Refused:
        return True
    return False


def _lower_source(project, target, key):
    """Return 'the <name> file (<path>)' for the highest file below `target` that holds `key`, else None."""
    names = [name for name, _ in files(project)]
    for name, path in files(project)[names.index(target) + 1:]:
        data, error = read(path)
        if not error and get_path(data, key) is not None:
            return f'the {name} file ({path})'
    return None


def write(project, target, sets=(), principle=None, dry_run=False):
    """Write settings to one file after checking scope and values; return (before, after, note).

    Keeps every key it does not change, including unknown ones. Refuses a broken
    file instead of rewriting it. The private file is git-ignored before it exists.
    One field of a whole-object setting (tracker, a hook, an environment, an access
    check) written to a file that lacks that object starts from the object the
    files below the target give, so the new file's object does not win with
    only that field, and nothing comes from a higher file.
    A write that changes `tracker.type` starts a new tracker object in the file, so
    the old tool's fields and a stale `tracker.description` go. A write that
    changes `estimates.scale` without a `split_at` drops the old split value, which
    belonged to the old scale (unset means the top of the new one). Every checked
    setting that changes in the file is checked, whichever key wrote it; when
    the bad value was copied from a lower file, the refusal names that file.
    """
    path = dict(files(project))[target]
    note = ''
    before, error = read(path)
    if error:
        raise Refused(f'{path} is not valid JSON ({error}); fix it by hand, it is never rewritten')
    after = copy.deepcopy(before)
    current = None
    named = dict(sets)
    new_type = named.get('tracker.type')
    fresh_tracker = new_type is not None and new_type != _start_value(project, target, before, 'tracker.type')
    rescaled = ('estimates.scale' in named and 'estimates.split_at' not in named
                and named['estimates.scale'] != _start_value(project, target, before, 'estimates.scale'))
    for key, value in sets:
        if target not in scope_of(key):
            raise Refused(f'{key} is saved in the {" or ".join(scope_of(key))} file, not the {target} file')
        check_value(key, value)
        prefix = whole_prefix(key)
        if prefix == 'tracker' and fresh_tracker:
            after['tracker'], fresh_tracker = {}, False
        elif prefix and prefix != key and get_path(after, prefix) is None:
            current = current or below(project, target)
            base = get_path(current, prefix)
            if isinstance(base, dict):
                set_path(after, prefix, copy.deepcopy(base))
        set_path(after, key, value)
    if rescaled and isinstance(after.get('estimates'), dict):
        after['estimates'].pop('split_at', None)
    for key in CHECKED:
        value = get_path(after, key)
        if value is not None and value != get_path(before, key):
            try:
                check_value(key, value)
            except Refused as e:
                source = _lower_source(project, target, key) if _copied_bad(project, target, before, named, key) else None
                raise Refused(f'{e}; the value comes from {source}: fix it there, or set it in this write'
                              if source else str(e)) from None
    if principle is not None:
        if target not in SCOPES['principles']:
            raise Refused('principles are saved in the user, project, or local file')
        items = list(get_path(after, 'principles') or [])
        if principle.strip() in items:
            note = 'principle already saved'
        else:
            items.append(principle.strip())
            check_principles(items)
            _check_secret(principle)
            after['principles'] = items
    if not dry_run and after != before:
        if target == 'local':
            note = 'git: ' + exclude_local(project)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(after, f, indent=2, ensure_ascii=False)
            f.write('\n')
        os.replace(tmp, path)
    return before, after, note


def _leaves(value, path=''):
    """Return the dotted paths of every leaf inside `value` (a dict's own keys, then deeper)."""
    if not isinstance(value, dict) or not value:
        return {path}
    return {leaf for k, v in value.items() for leaf in _leaves(v, f'{path}.{k}' if path else k)}


def _drops_a_key(before, after):
    """Return True when a leaf of `before` is missing from `after` (a key the write removed)."""
    if not isinstance(before, dict):
        return False
    return any(get_path(after, leaf) is None for leaf in _leaves(before))


def _parse_set(item):
    """Parse KEY=VALUE; VALUE is JSON when it parses (true, 3, {...}), else a plain string."""
    if '=' not in item:
        raise argparse.ArgumentTypeError(f'expected KEY=VALUE, got {item!r}')
    key, raw = item.split('=', 1)
    try:
        value = json.loads(raw)
    except ValueError:
        value = raw
    return key.strip(), value


def main(argv=None):
    """Run the command line; see the module docstring."""
    ap = argparse.ArgumentParser(description='Resolve or write the Xelnaga config.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('resolve', help='print the merged settings and the files used')
    r.add_argument('--project', default='.')
    r.add_argument('--key', help='also print the ticket folder for this ticket key')
    r.add_argument('--json', action='store_true')
    w = sub.add_parser('write', help='save settings to one file')
    w.add_argument('--project', default='.')
    w.add_argument('--file', required=True, choices=('local', 'project', 'user'))
    w.add_argument('--set', action='append', default=[], type=_parse_set, metavar='KEY=VALUE')
    w.add_argument('--add-principle')
    w.add_argument('--dry-run', action='store_true')
    args = ap.parse_args(argv)
    project = project_root(args.project)

    if args.cmd == 'resolve':
        settings, report = resolve(project)
        out = {'project': project, 'files': report, 'config_line': config_line(report, settings, project),
               'settings': masked(settings)}
        if args.key:
            out['ticket_folder'] = ticket_folder(project, settings, args.key)
        if args.json:
            print(json.dumps(out, indent=2, ensure_ascii=False))
        else:
            for f in report:
                print(f'{f["name"]:8} {f["state"]:8} {f["path"]}' if f['state'] in ('used', 'missing')
                      else f'{f["name"]:8} {f["path"]} — {f["state"]}, skipped')
            print(out['config_line'])
            if args.key:
                print(f'ticket folder: {out["ticket_folder"]}')
            print(json.dumps(out['settings'], indent=2, ensure_ascii=False))
        return 0

    if not args.set and args.add_principle is None:
        ap.error('write needs --set or --add-principle')
    try:
        before, after, note = write(project, args.file, args.set, args.add_principle, args.dry_run)
    except Refused as e:
        print(f'refused: {e}', file=sys.stderr)
        return 1
    path = dict(files(project))[args.file]
    keys = []
    for k, _ in args.set:  # a whole object copied in, retyped, or losing a key is shown whole
        prefix = whole_prefix(k)
        retyped = prefix == 'tracker' and get_path(before, 'tracker.type') != get_path(after, 'tracker.type')
        old = get_path(before, prefix) if prefix else None
        if prefix and (old is None or retyped or _drops_a_key(old, get_path(after, prefix))):
            k = prefix
        keys += [] if k in keys else [k]
    keys += ['principles'] if args.add_principle is not None else []
    print(f'{"would write" if args.dry_run else "wrote"} {path}' + ('' if after != before else ' (no change)'))
    for k in keys:
        print(f'  {k}: {json.dumps(masked(get_path(before, k), k.split(".")[-1]), ensure_ascii=False)}'
              f' → {json.dumps(masked(get_path(after, k), k.split(".")[-1]), ensure_ascii=False)}')
    if note:
        print(f'  {note}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
