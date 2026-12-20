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

The shared project file comes with the repo, so it is not trusted the way the
user's own files are: a `${VAR}` in a value from it is never filled, and a command
from it runs only after the user approved that exact command once. The approval is
saved in the private file as a hash per command (`trust`). A `team` value from it is
listed with the user's own value, for Raynor to ask before members start. A private file that came
with the repo too (git tracks it, a folder on its path is a link, it sits in a
submodule, git cannot tell, or the clone's exclude file does not list it) counts as shared, and so does a value no file can be
traced to. A command from a shared file that holds a `${…}` or secret-shaped text
cannot be approved. Names of
environments, hooks and access checks may hold only letters, digits, `_` and `-`;
another name is skipped when a file is read, with a note.

Usage:
  xelnaga_config.py resolve [--project DIR] [--key KEY] [--json]
  xelnaga_config.py write --file local|project|user --set KEY=VALUE ... [--project DIR] [--dry-run]
  xelnaga_config.py write --file local|project|user --add-principle TEXT [--project DIR] [--dry-run]
  xelnaga_config.py trust --command PATH=SHA256 [PATH=SHA256 ...] [--project DIR]

`XELNAGA_USER_CONFIG` overrides the user-file path (tests set it, so they never
touch the real ~/.claude/xelnaga.json). Values such as `${VAR}` are never expanded.

Exit status: 0 done (a broken file is reported, not fatal); 1 the write was refused;
2 bad arguments.
"""
import argparse
import copy
import hashlib
import json
import os
import re
import stat
import subprocess
import sys

LOCAL = os.path.join('.claude', 'xelnaga.local.json')
PROJECT = os.path.join('.claude', 'xelnaga.json')
USER_ENV = 'XELNAGA_USER_CONFIG'
READ_MAX = 1024 * 1024  # a config file over 1 MB is refused, like a broken one

# Built-in defaults: what Xel uses with no config file at all.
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
    # Each member's model and effort at team start. A member or field not listed runs
    # like Raynor; Raynor never starts one above its own (team.md § Model and effort).
    'team': {'horner': {'model': 'sonnet', 'effort': 'medium'}, 'nova': {'model': 'sonnet', 'effort': 'medium'},
             'artanis': {'model': 'sonnet', 'effort': 'medium'}, 'ada': {'model': 'sonnet', 'effort': 'low'}},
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
           'tracker.description', 'tracker.jira.site', 'tracker.jira.projects', 'estimates', 'team')
KEY = re.compile(r'[A-Za-z][A-Za-z0-9_]{0,19}')  # a Jira project or Linear team key, not a ticket key: no dash
ESTIMATE_WHO = ('none', 'one', 'dev+qa')
ESTIMATE_KEYS = ('who', 'scale', 'split_at')
TIME_UNITS = ('hours', 'days', 'weeks')  # a time scale: an amount in this unit, no top
SCALE_MAX = 12
SCALE_LABEL_LEN = 10
PRINCIPLE_LEN = 200
TEAM_MEMBERS = ('horner', 'tychus', 'nova', 'zeratul', 'ada', 'artanis')  # the members Raynor starts
EFFORTS = ('low', 'medium', 'high', 'xhigh', 'max')
# A family name or a full model id (at most 31 characters, so it never reads as a secret), with an optional [1m].
MODEL = re.compile(r'(?:opus|sonnet|haiku|fable|claude-[a-z0-9][a-z0-9.-]{0,23})(?:\[1m\])?')
TEAM_RULE = (f'team holds, per member ({", ".join(TEAM_MEMBERS)}), a model (opus, sonnet, haiku, fable, or a full '
             f'claude-… model id, each with an optional [1m]) and an effort ({", ".join(EFFORTS)}); '
             'null means like Raynor')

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
    'team': ('user', 'project', 'local'),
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
NAME = re.compile(r'[A-Za-z0-9_-]+')  # an environment, hook or access-check name: safe in a path and a shell
NAMED = ('environments.list', 'hooks', 'access_checks')  # objects whose keys are such names
PLAIN_URL = re.compile(r'(?i)https?://(?:[^\s$`\'"\\;|<>(){}&]|&(?![./~]))+')  # no shell can read more into it
PLAIN_TCP = re.compile(r'[A-Za-z0-9._:\[\]-]+')  # host:port
UNKNOWN = 'unknown'  # the source of a value no file can be traced to: counts as shared
REF = re.compile(r'\$\{([A-Za-z_][A-Za-z0-9_]*)\}')  # a plain `${NAME}` reference, read from the environment at run time
ANY_REF = re.compile(r'\$\{')  # any `${…}`: never filled when it comes from a shared file
TRUST_KEY = 'trusted_commands'  # in the private file only: {command path: "sha256:<hex>"}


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
    """Return (data, error) for one file: ({}, None) when missing, (None, message) when broken.

    Only a regular file (links followed) of at most READ_MAX bytes is read, so a
    repo cannot point a config file at a device, a pipe, or an endless file.
    """
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            return None, 'not a regular file'
        with open(path, encoding='utf-8') as f:
            text = f.read(READ_MAX + 1)
        if len(text.encode('utf-8')) > READ_MAX:
            return None, 'too large (over 1 MB)'
        data = json.loads(text)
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
            settings = merge(settings, checked_names(data)[0])
    return settings


def resolve(project):
    """Return (settings, report) for a project folder.

    `report` lists each file as {name, path, state}, where state is `used`,
    `missing`, or `broken: <parse error>`. The file the principles come from also
    gets `principles: {kept, dropped}` (the read cap); a file with names or team
    the rules do not allow gets `skipped: [paths]` (see `checked_names`), and one
    with `team` values they do not allow `team_skipped: [paths]` (see `checked_team`).
    """
    settings, report = copy.deepcopy(DEFAULTS), []
    layers = []
    for name, path in files(project):
        data, error = read(path)
        if error:
            state = f'broken: {error}'
        elif os.path.exists(path):
            state = 'used'
            data, skipped = checked_names(data)
            data, team_skipped = checked_team(data)
            layers.append(data)
        else:
            state = 'missing'
        report.append({'name': name, 'path': path, 'state': state})
        if state == 'used' and skipped:
            report[-1]['skipped'] = skipped
        if state == 'used' and team_skipped:
            report[-1]['team_skipped'] = team_skipped
    for data in reversed(layers):  # lowest first, so higher files win
        settings = merge(settings, data)
    source = next((r for r, data in zip([r for r in report if r['state'] == 'used'], layers)
                   if 'principles' in data), None)
    settings['principles'], dropped = capped_principles(settings.get('principles'))
    if source is not None:
        source['principles'] = {'kept': len(settings['principles']), 'dropped': dropped}
    return settings, report


def checked_names(data):
    """Return (data, skipped) with every name the rules do not allow taken out of a file's data.

    An environment, hook or access-check name, and `environments.default`, must
    match NAME; any other key must not hold a dot. A dotted name would read as a
    different path, so the trust rules could not tell which file it came from, and
    a name reaches shell commands through `{env}`. `skipped` lists the dotted paths.
    """
    out, skipped = copy.deepcopy(data), []

    def walk(obj, path):
        if isinstance(obj, list):
            for item in obj:
                walk(item, path)
            return
        if not isinstance(obj, dict):
            return
        for k in list(obj):
            sub = f'{path}.{k}' if path else k
            if not (NAME.fullmatch(k) if path in NAMED else '.' not in k):
                del obj[k]
                skipped.append(sub)
            elif sub != TRUST_KEY:  # its keys are command paths, with dots
                walk(obj[k], sub)
    walk(out, '')
    default = get_path(out, 'environments.default')
    if default is not None and not (isinstance(default, str) and NAME.fullmatch(default)):
        del out['environments']['default']
        skipped.append('environments.default')
    return out, sorted(skipped)


def team_faults(team):
    """Return the dotted paths in a `team` object that TEAM_RULE does not allow, sorted."""
    if not isinstance(team, dict):
        return ['team']
    faults = []
    for member, choice in team.items():
        if member not in TEAM_MEMBERS or not isinstance(choice, dict):
            faults.append(f'team.{member}')
            continue
        for field, value in choice.items():
            if not (field in ('model', 'effort') and value is None  # like Raynor
                    or field == 'model' and isinstance(value, str) and MODEL.fullmatch(value)
                    or field == 'effort' and isinstance(value, str) and value in EFFORTS):
                faults.append(f'team.{member}.{field}')
    return sorted(faults)


def checked_team(data):
    """Return (data, skipped) with every `team` value TEAM_RULE does not allow taken out of a file's data.

    The values go straight into the session tools, so a file written by hand or
    committed by anyone on the repo cannot pass anything else to them.
    """
    if 'team' not in data:
        return data, []
    out, faults = copy.deepcopy(data), team_faults(data['team'])
    for path in faults:
        parent, _, last = path.rpartition('.')
        del (out if parent == '' else get_path(out, parent))[last]
    return out, faults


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
    trust = trust_report(project, settings)
    if trust['local_why'] and any(r['name'] == 'local' and r['state'] != 'missing' for r in report):
        line += f' · your private file counts as shared ({LOCAL_WHY[trust["local_why"]]})'
    for what, field in (('name', 'skipped'), ('team value', 'team_skipped')):
        n = sum(len(r.get(field, ())) for r in report)
        if n:
            line += f' · {n} bad {what}{"s" if n > 1 else ""} skipped'
    if trust['team']:
        n = len(trust['team'])
        line += f' · {n} team value{"s" if n > 1 else ""} from a shared file need{"" if n > 1 else "s"} your yes'
    waiting = [c for c in trust['commands'] if not c['trusted'] and not c['cannot']]
    if waiting:
        line += (f' · {len(waiting)} shared command{"s need" if len(waiting) > 1 else " needs"} your yes')
    groups = {}  # (here?, what to do) -> count, in the order first seen
    for c in trust['commands']:
        if c['cannot']:
            key = (True, 'your private file counts as shared') if c['cannot'] == 'here' else (False, HINT[c['file']])
            groups[key] = groups.get(key, 0) + 1
    for (here, hint), n in groups.items():
        line += f' · {n} shared command{"s" if n > 1 else ""} cannot be approved{" here" if here else ""} ({hint})'
    source = next((r for r in report if 'principles' in r), None)
    if source:
        p = source['principles']
        where = short_path(source['path'], project)
        line += (f' · principles: {p["kept"]} ({where}' +
                 (f'; {p["kept"] + p["dropped"]}, {p["dropped"]} dropped)' if p['dropped'] else ')'))
    return line


# ---- trust: values and commands from the shared project file ----

def _git(folder, *args):
    """Return (exit status, stdout) of one git command in `folder`; (None, '') when git cannot run."""
    try:
        done = subprocess.run(['git', '-C', folder, *args], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None, ''
    return done.returncode, done.stdout.strip()


# Why the private file counts as shared, as the notes say it.
LOCAL_WHY = {'link': 'it is reached through a link',
             'submodule': 'it sits in another git repo, such as a submodule',
             'tracked': 'git tracks it, which means it came with the repo',
             'no-git': 'git cannot tell whether it came with the repo',
             'not-excluded': "this clone's exclude file does not list it"}


def local_fix(why):
    """Return what the user can do so the private file counts as their own again."""
    if why == 'not-excluded':
        return (f"if you made it, add the line /{LOCAL.replace(os.sep, '/')} to .git/info/exclude; "
                'otherwise delete it and run setup')
    return 'make .claude a plain folder in this git repo, with the file untracked'


def private_risk(project):
    """Return why the private file is not the user's own (a LOCAL_WHY key), or None when it is.

    A link on its path (folder or file) or another git repo around it (a submodule)
    means the repo, or some other place, chose where it lives. git tracking it means
    it came with the repo; git is asked from the project root, ignoring case, since
    a case-insensitive disk opens `.Claude/XELNAGA.LOCAL.JSON` as the private file.
    When git cannot answer (not a repo, git missing or failing, or a `.git` file that
    points at another clone's git folder), it counts as shared.
    Last, the clone's own exclude file must list it (the writer adds the line before
    its first write): an untracked file can also arrive in an archive or a copied
    folder, and the user's own `git init` would hide where it came from.
    """
    part = project
    for piece in LOCAL.split(os.sep):
        part = os.path.join(part, piece)
        if os.path.islink(part):
            return 'link'
    code, top = _git(project, 'rev-parse', '--show-toplevel')
    if code != 0 or not _own_git_folder(project, top):
        return 'no-git'
    folder = os.path.realpath(os.path.dirname(os.path.join(project, LOCAL)))
    if os.path.isdir(folder) and _git(folder, 'rev-parse', '--show-toplevel') != (0, top):
        return 'submodule'
    code, _ = _git(project, 'ls-files', '--error-unmatch', ':(icase)' + LOCAL.replace(os.sep, '/'))
    if code not in (0, 1):
        return 'no-git'
    if code == 0:
        return 'tracked'
    return None if _excluded(project) else 'not-excluded'


def _exclude_file(project):
    """Return the clone's exclude file (shared by all its worktrees), or None when git cannot tell.

    `--git-common-dir` may answer with a path relative to the project folder (the
    `-C` folder); it is resolved against that folder, not the process's own, so
    this works on any git 2.x (no `--path-format`, which needs git 2.31).
    """
    code, common = _git(project, 'rev-parse', '--git-common-dir')
    if code != 0 or not common or '\n' in common:
        return None
    common = os.path.realpath(os.path.join(project, common))
    return os.path.join(common, 'info', 'exclude') if os.path.isdir(common) else None


def _excluded(project):
    """Return True when the clone's exclude file lists the private file."""
    path, rel = _exclude_file(project), LOCAL.replace(os.sep, '/')
    data, error = read_text(path) if path else (None, 'no git')
    return not error and any(line.strip() in (rel, '/' + rel) for line in data.splitlines())


def read_text(path):
    """Return (text, error) for a small regular text file: ('', None) when missing."""
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            return None, 'not a regular file'
        with open(path, encoding='utf-8') as f:
            text = f.read(READ_MAX + 1)
    except FileNotFoundError:
        return '', None
    except (OSError, ValueError) as e:
        return None, str(e)
    return (None, 'too large') if len(text) > READ_MAX else (text, None)


def save_risk(project):
    """Return why Xel may not save to the private file (a LOCAL_WHY key), or None.

    The same reasons as `private_risk`, but a private file that does not exist yet
    may be created even when the exclude file lacks its line: the writer adds the
    line first, so the file is the user's own from the start.
    """
    why = private_risk(project)
    if why == 'not-excluded' and not os.path.lexists(os.path.join(project, LOCAL)):
        return None
    return why


def _own_git_folder(project, top):
    """Return True when the repo's git data belongs to this checkout.

    A main checkout keeps it in `<top>/.git`; a linked worktree has its own git
    folder inside the clone's common one. A `.git` file that points at another
    clone (git folder and common folder the same, but not `<top>/.git`) would
    borrow that clone's exclude file, so it does not count.
    """
    found = []
    for flag in ('--git-dir', '--git-common-dir'):
        code, out = _git(project, 'rev-parse', flag)
        if code != 0 or not out or '\n' in out:
            return False
        found.append(os.path.realpath(os.path.join(project, out)))
    git_dir, common = found
    return git_dir != common or git_dir == os.path.realpath(os.path.join(top, '.git'))


def local_tracked(project):
    """Return True when the private file counts as shared (see `private_risk`)."""
    return private_risk(project) is not None


def shared_files(project):
    """Return the sources not trusted as the user's own: the project file, UNKNOWN, and a private file from the repo."""
    return {'project', UNKNOWN} | ({'local'} if local_tracked(project) else set())


# How a value's source is named in a note, and what the user can do about it.
WHERE = {'project': 'from the shared project file',
         'local': 'from your private file (it counts as shared)',
         UNKNOWN: 'from a place the resolver cannot trace'}
FIX = {'project': 'move it to your private file to use it',
       'local': 'make the private file your own (in this git repo, not tracked, not behind a link, '
                'listed in .git/info/exclude) to use it',
       UNKNOWN: 'check the names in your config files'}


# Why a shared command can never be approved.
CANNOT = {'secret': 'holds secret-shaped text, which cannot be shown whole',
          'ref': 'holds a ${…}, which is never filled from a shared file',
          'here': 'cannot be approved while your private file counts as shared'}


# What to do about a command that cannot be approved, in the Config: line.
HINT = {'project': 'move to your private file', 'local': 'make your private file your own',
        UNKNOWN: 'check the names in your config files'}


def _layers(project):
    """Return [(name, data)] for each readable file, highest first, with bad names taken out."""
    out = []
    for name, path in files(project):
        data, error = read(path)
        if not error:
            out.append((name, checked_team(checked_names(data)[0])[0]))
    return out


def source_of(project, key, layers=None):
    """Return the file a resolved value comes from: `local`, `project`, `user`, `default`, or UNKNOWN.

    A key inside a whole object comes from the highest file holding that object;
    any other key from the highest file holding the key itself. A key no file holds
    is `default` only when the defaults hold it; otherwise it is UNKNOWN, which
    counts as shared. A key set to null is held: it wins the merge. `layers` (from `_layers`) saves reading the files again.
    """
    key = whole_prefix(key) or key
    for name, data in layers if layers is not None else _layers(project):
        if _holds(data, key):
            return name
    return 'default' if _holds(DEFAULTS, key) else UNKNOWN


def _holds(data, key):
    """Return True when a dotted key is present in `data`, even with a null value (it wins a merge)."""
    parent, _, last = key.rpartition('.')
    obj = get_path(data, parent) if parent else data
    return isinstance(obj, dict) and last in obj


def _given(value):
    """Return True when a config slot holds something: not None, not empty, not only spaces."""
    return value not in (None, '', [], {}) and not (isinstance(value, str) and not value.strip())


def command_text(value):
    """Return a command as the user sees it: the text itself, or the JSON of a list or object."""
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def commands(settings):
    """Return [(path, command)] for every value Xel would run or hand to a shell.

    That is a hook's `command`, an access check's `command`, an environment's `logs`,
    and an access check's `url` or `tcp` or a `health` entry that is not plain (a
    PLAIN_URL or PLAIN_TCP string). A command written as a list or an object is
    listed as its JSON, and so is a hook that is not an object. Paths are dotted,
    with a list index where the value sits in a list (`access_checks.staging.0.command`).
    """
    found = []
    for name, hook in sorted((settings.get('hooks') or {}).items()):
        if isinstance(hook, dict):
            if _given(hook.get('command')):
                found.append((f'hooks.{name}.command', command_text(hook['command'])))
        elif _given(hook):
            found.append((f'hooks.{name}', command_text(hook)))
    for env, targets in sorted((settings.get('access_checks') or {}).items()):
        for i, target in enumerate(targets if isinstance(targets, list) else []):
            if not isinstance(target, dict):
                continue
            for kind, plain in (('command', None), ('url', PLAIN_URL), ('tcp', PLAIN_TCP)):
                value = target.get(kind)
                if _given(value) and not (plain and isinstance(value, str) and plain.fullmatch(value)):
                    found.append((f'access_checks.{env}.{i}.{kind}', command_text(value)))
    for env, conf in sorted(((settings.get('environments') or {}).get('list') or {}).items()):
        if not isinstance(conf, dict):
            continue
        if _given(conf.get('logs')):
            found.append((f'environments.list.{env}.logs', command_text(conf['logs'])))
        health = conf.get('health')
        for i, entry in enumerate(health if isinstance(health, list) else [health]):
            if _given(entry) and not (isinstance(entry, str) and PLAIN_URL.fullmatch(entry)):
                found.append((f'environments.list.{env}.health.{i}', command_text(entry)))
    return found


def command_hash(command):
    """Return the hash a trust record keeps for one exact command."""
    return 'sha256:' + hashlib.sha256(command.encode('utf-8')).hexdigest()


def _trust_record(project):
    """Return the saved approvals from the private file, or {} when it is tracked, missing, or broken."""
    if local_tracked(project):
        return {}
    data, error = read(dict(files(project))['local'])
    record = None if error else data.get(TRUST_KEY)
    return record if isinstance(record, dict) else {}


def trust_report(project, settings=None):
    """Return what Xel may not use from the shared files as they are.

    Returns:
        {'shared': the shared file names, 'local_tracked': bool, 'local_why': a LOCAL_WHY key or None,
         'commands': [{path, command, file, hash, cannot, trusted}] for each command from a shared file,
         'unfilled': [{path, file}] for each value from a shared file that holds a `${…}`,
         'not_read': [{path, file}] for each shared `settings_file` outside the project,
         'team': [{path, value, file, mine}] for each `team` value from a shared file, where
         `mine` is the value the user's own files and the defaults give (None: like Raynor)}.
        `cannot` says why a command can never be approved, else None: `secret` (it
        holds secret-shaped text, so it cannot be shown whole) or `ref` (it holds a
        `${…}`, which is never filled from a shared file), or `here` (the private file
        counts as shared, so no yes can be saved; see `save_risk`). Such a command is
        never trusted.
    """
    settings = settings if settings is not None else resolve(project)[0]
    why, unsaved = private_risk(project), save_risk(project)
    shared = {'project', UNKNOWN} | ({'local'} if why else set())
    record, layers = _trust_record(project), _layers(project)
    found = []
    for path, command in commands(settings):
        file = source_of(project, path, layers)
        if file in shared:
            digest = command_hash(command)
            cannot = ('secret' if looks_secret(command) else 'ref' if ANY_REF.search(command)
                      else 'here' if unsaved else None)
            found.append({'path': path, 'command': command, 'file': file, 'hash': digest, 'cannot': cannot,
                          'trusted': cannot is None and record.get(path) == digest})
    unfilled = []
    for path in sorted(_leaves(settings)):
        value = get_path(settings, path)
        file = source_of(project, path, layers)
        if file in shared and ANY_REF.search(json.dumps(value, ensure_ascii=False)):
            unfilled.append({'path': path, 'file': file})
    not_read = []
    for env, conf in sorted(((settings.get('environments') or {}).get('list') or {}).items()):
        path = f'environments.list.{env}.settings_file'
        value = conf.get('settings_file') if isinstance(conf, dict) else None
        file = source_of(project, path, layers)
        if value is not None and file in shared and not _inside(project, value):
            not_read.append({'path': path, 'file': file})
    return {'shared': sorted(shared), 'local_tracked': bool(why), 'local_why': why, 'save_why': unsaved,
            'commands': found,
            'unfilled': unfilled, 'not_read': not_read, 'team': _shared_team(project, settings, shared, layers)}


def _shared_team(project, settings, shared, layers):
    """Return [{path, value, file, mine}] for each resolved `team` value that comes from a shared file.

    The shared file only suggests a line-up: Raynor shows these and asks the user
    once whether to use them or `mine`, the value from the user's own files and the
    defaults (None means like Raynor). A value equal to `mine` changes nothing, so
    it is left out, and a repo that agrees with the user raises no question.
    """
    own = DEFAULTS['team']
    for name, data in reversed(layers):  # lowest first, so higher own files win
        if name not in shared and isinstance(data.get('team'), dict):
            own = merge(own, data['team'])
    out = []
    for member, choice in sorted((settings.get('team') or {}).items()):
        for field, value in sorted(choice.items() if isinstance(choice, dict) else ()):
            path = f'team.{member}.{field}'
            file = source_of(project, path, layers)
            mine = get_path(own, f'{member}.{field}')
            if file in shared and value != mine:
                out.append({'path': path, 'value': value, 'file': file, 'mine': mine})
    return out


def _inside(project, value):
    """Return True when `value` is a path that stays inside the project, links followed."""
    if not isinstance(value, str) or not value.strip() or '$' in value or value.startswith('~'):
        return False
    root = os.path.realpath(project)
    return os.path.realpath(os.path.join(root, value)).startswith(root + os.sep)


def trust(project, approvals):
    """Save the user's yes for shared commands in the private file; return the private file's path.

    Args:
        approvals: [(path, hash)] exactly as `resolve` showed them. A command that
            changed since it was shown (another hash), or a path that is not a shared
            command, is refused, so the yes covers only what the user saw.
    """
    why = save_risk(project)
    if why:
        raise Refused(f'{LOCAL} counts as shared ({LOCAL_WHY[why]}); {local_fix(why)}')
    current = {c['path']: c for c in trust_report(project)['commands']}
    for path, digest in approvals:
        if path not in current:
            raise Refused(f'{path} is not a command from the shared project file')
        if current[path]['cannot']:
            raise Refused(f'{path} {CANNOT[current[path]["cannot"]]}, so it cannot be approved; '
                          f'{FIX[current[path]["file"]]}')
        if current[path]['hash'] != digest:
            raise Refused(f'{path} changed since it was shown; show it again and ask again')
    path = dict(files(project))['local']
    before, error = read(path)
    if error:
        raise Refused(f'{path} is not valid JSON ({error}); fix it by hand, it is never rewritten')
    after = copy.deepcopy(before)
    record = after.get(TRUST_KEY) if isinstance(after.get(TRUST_KEY), dict) else {}
    record.update(dict(approvals))
    after[TRUST_KEY] = record
    _save(project, 'local', path, after)
    return path


def _save(project, target, path, after):
    """Write `after` to one file atomically; the private file is git-ignored first. Return a note."""
    note = 'git: ' + exclude_local(project) if target == 'local' else ''
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(after, f, indent=2, ensure_ascii=False)
        f.write('\n')
    os.replace(tmp, path)
    return note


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
    elif key == 'team' and team_faults(value):
        raise Refused(f'{team_faults(value)[0]}: {TEAM_RULE}')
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
    if head in SCOPES and head in ('tracker', 'estimates', 'team', 'environments', 'hooks', 'access_checks'):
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
    """Make sure the clone's exclude file lists the private file, even when a `.gitignore` covers it.

    That line is what makes the private file the user's own (see `private_risk`).
    Returns a short note of what was done. Outside git there is nothing to do.
    """
    rel = LOCAL.replace(os.sep, '/')
    git = ['git', '-C', project]
    path = _exclude_file(project)
    if path is None:
        return 'not a git repo; nothing to ignore'
    if _excluded(project):
        return 'already ignored'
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
    why = save_risk(project) if target == 'local' else None
    if why:  # a value saved there would count as shared, or land where the user did not choose
        raise Refused(f'{LOCAL} is not saved: {LOCAL_WHY[why]}, so it counts as shared; {local_fix(why)}')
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
    new_bad = set(checked_names(after)[1]) - set(checked_names(before)[1])
    if new_bad:
        raise Refused(f'{sorted(new_bad)[0]}: a name may hold only letters, digits, _ and -')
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
        note = _save(project, target, path, after) or note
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


def _parse_approval(item):
    """Parse PATH=SHA256 as `resolve` prints it (the hash keeps its `sha256:` prefix)."""
    if '=' not in item:
        raise argparse.ArgumentTypeError(f'expected PATH=SHA256, got {item!r}')
    path, digest = item.split('=', 1)
    return path.strip(), digest.strip()


def _shown(data, key):
    """Return a file's value at `key` as JSON with secrets hidden, or `(not set)` when the key is absent."""
    if not _holds(data, key):
        return '(not set)'
    return json.dumps(masked(get_path(data, key), key.split('.')[-1]), ensure_ascii=False)


def _settings_with(project, target, data):
    """Return the merged settings as `resolve` gives them, with `data` in place of the `target` file."""
    settings = copy.deepcopy(DEFAULTS)
    for name, path in reversed(files(project)):  # lowest first, so higher files win
        layer = data if name == target else read(path)[0]
        if layer:
            settings = merge(settings, checked_team(checked_names(layer)[0])[0])
    return settings


def _team_word(value):
    """Return a `team` value as the user reads it: the value, or "like Raynor" for None."""
    return 'like Raynor' if value is None else value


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
    t = sub.add_parser('trust', help="save the user's yes for shared commands, as resolve showed them")
    t.add_argument('--project', default='.')
    t.add_argument('--command', action='extend', nargs='+', required=True, type=_parse_approval, metavar='PATH=SHA256')
    args = ap.parse_args(argv)
    project = project_root(args.project)

    if args.cmd == 'resolve':
        settings, report = resolve(project)
        trust_out = trust_report(project, settings)
        for c in trust_out['commands']:
            c['command'] = masked(c['command'])  # one changed by masking has cannot='secret', so it is never trusted
        out = {'project': project, 'files': report, 'config_line': config_line(report, settings, project),
               'trust': trust_out, 'settings': masked(settings)}
        if args.key:
            out['ticket_folder'] = ticket_folder(project, settings, args.key)
        if args.json:
            print(json.dumps(out, indent=2, ensure_ascii=False))
        else:
            for f in report:
                print(f'{f["name"]:8} {f["state"]:8} {f["path"]}' if f['state'] in ('used', 'missing')
                      else f'{f["name"]:8} {f["path"]} — {f["state"]}, skipped')
                for bad in f.get('skipped', ()):
                    print(f'skipped: {bad} in the {f["name"]} file (a name may hold only letters, digits, _ and -)')
                for bad in f.get('team_skipped', ()):
                    print(f'skipped: {bad} in the {f["name"]} file ({TEAM_RULE})')
            print(out['config_line'])
            for c in trust_out['commands']:
                if c['cannot'] == 'ref':
                    continue  # listed once, under "not filled", with what to do
                if c['cannot'] == 'here':
                    print(f'cannot approve here: {c["path"]} ({WHERE[c["file"]]}): your private file counts as '
                          f'shared ({LOCAL_WHY[trust_out["save_why"]]}); {local_fix(trust_out["save_why"])}')
                    continue
                if c['cannot']:
                    print(f'cannot approve: {c["path"]} ({WHERE[c["file"]]}) {CANNOT[c["cannot"]]}; {FIX[c["file"]]}')
                    continue
                state = 'approved' if c['trusted'] else 'needs your yes'
                print(f'{state}: {c["path"]} ({WHERE[c["file"]]}) {c["hash"]}\n    {c["command"]}')
            for t in trust_out['team']:
                print(f'shared team value: {t["path"]} = {_team_word(t["value"])} ({WHERE[t["file"]]}); '
                      f'yours: {_team_word(t["mine"])}')
            for u in trust_out['unfilled']:
                print(f'not filled: {u["path"]} ({WHERE[u["file"]]}, holds a ${{…}}; {FIX[u["file"]]})')
            for n in trust_out['not_read']:
                print(f'not read: {n["path"]} ({WHERE[n["file"]]}, points outside the repo)')
            if args.key:
                print(f'ticket folder: {out["ticket_folder"]}')
            print(json.dumps(out['settings'], indent=2, ensure_ascii=False))
        return 0

    if args.cmd == 'trust':
        try:
            path = trust(project, args.command)
        except Refused as e:
            print(f'refused: {e}', file=sys.stderr)
            return 1
        print(f'approved in {path}: ' + ', '.join(p for p, _ in args.command))
        waiting = [c['path'] for c in trust_report(project)['commands'] if not c['trusted'] and not c['cannot']]
        if waiting:
            print('still not approved: ' + ', '.join(waiting))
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
    now, then = _settings_with(project, args.file, before), _settings_with(project, args.file, after)
    for k in keys:
        line = f'  {k}: {_shown(before, k)} → {_shown(after, k)}'
        if k == 'team' or k.startswith('team.'):  # null and a missing field read alike in the file; say what runs
            effect = [f'{m}.{f} {_team_word(get_path(now, f"team.{m}.{f}"))} → {_team_word(get_path(then, f"team.{m}.{f}"))}'
                      for m in TEAM_MEMBERS for f in ('model', 'effort')
                      if get_path(now, f'team.{m}.{f}') != get_path(then, f'team.{m}.{f}')]
            line += f' (in effect: {"; ".join(effect) or "no change"})'
        print(line)
    if note:
        print(f'  {note}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
