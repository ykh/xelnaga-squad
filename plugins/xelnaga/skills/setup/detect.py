#!/usr/bin/env python3
"""Detect what `/xelnaga:setup` can learn without asking (stdlib only).

Read-only and local: it runs `git` on the project, reads a few project files and
gh's own host file, and never writes, never calls the network, and never scans
the home folder. Each item is either found (`"value"`) or comes back as a
question (`"ask": true` with `"why"`); a failed detection is never an error.

Usage: detect.py [--project DIR]   (prints JSON)

`GH_CONFIG_DIR` (as gh itself uses it) points to gh's config folder; tests set
it to an empty folder to look logged out.
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True  # never write __pycache__ into the plugin folder
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import xelnaga_config  # noqa: E402  (the resolver, for the existing-config check)

CONVENTIONAL = re.compile(r'^(feat|fix|docs|refactor|test|chore|perf|build|ci|style|revert)(\([^)]+\))?!?: \S')
PR_TEMPLATES = ('.github/pull_request_template.md', '.github/PULL_REQUEST_TEMPLATE.md',
                'pull_request_template.md', 'docs/pull_request_template.md', '.github/PULL_REQUEST_TEMPLATE')
COMMITS = 30


def found(value, **extra):
    """Return a found item."""
    return {'value': value, **extra}


def ask(why):
    """Return an item that setup must ask, with the reason detection failed."""
    return {'value': None, 'ask': True, 'why': why}


def git(project, *args):
    """Run a read-only git command; return its stdout, or None when it fails."""
    try:
        r = subprocess.run(['git', '-C', project, *args], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def owner_name(url):
    """Return `owner/name` from a GitHub-style remote URL, or None."""
    m = re.search(r'[:/]([^/:]+)/([^/]+?)(\.git)?/?$', url or '')
    return f'{m.group(1)}/{m.group(2)}' if m else None


def detect_git(project):
    """Return the git items: repo, origin remote, default branch, commit style, and the main folder."""
    if git(project, 'rev-parse', '--git-dir') is None:
        why = 'not a git repository'
        return {'repo': ask(why), 'remote': ask(why), 'base_branch': ask(why), 'commit_style': ask(why)}, None
    top = git(project, 'rev-parse', '--show-toplevel')
    common = git(project, 'rev-parse', '--git-common-dir')  # may be relative to the project folder; no
    # --path-format, which git before 2.31 echoes back as a line of its own
    common = os.path.realpath(os.path.join(project, common)) if common and '\n' not in common else None
    main = os.path.dirname(common) if common and os.path.basename(common) == '.git' else top
    items = {'repo': found(top)}

    url = git(project, 'remote', 'get-url', 'origin')
    items['remote'] = found(url, repo=owner_name(url)) if url else ask('no origin remote')

    head = git(project, 'symbolic-ref', '--short', 'refs/remotes/origin/HEAD')
    if head:
        items['base_branch'] = found(head.split('/', 1)[1], source='origin/HEAD')
    else:
        local = [b for b in ('main', 'master') if git(project, 'rev-parse', '--verify', '--quiet', f'refs/heads/{b}')]
        items['base_branch'] = found(local[0], source='local branch') if len(local) == 1 else ask(
            'no origin/HEAD and no single main or master branch')

    log = git(project, 'log', f'-n{COMMITS}', '--format=%s')
    subjects = [s for s in (log or '').splitlines() if s and not s.startswith(('Merge ', 'Revert "'))]
    if len(subjects) < 5:
        items['commit_style'] = ask(f'only {len(subjects)} commits to read')
    else:
        share = sum(1 for s in subjects if CONVENTIONAL.match(s)) / len(subjects)
        style = 'conventional' if share >= 0.8 else 'other' if share <= 0.2 else None
        items['commit_style'] = (found(style, conventional_share=round(share, 2)) if style
                                 else ask(f'mixed history ({round(share * 100)}% Conventional Commits)'))
    return items, main


def gh_login():
    """Return whether gh has a logged-in host, from gh's own hosts file (no network call)."""
    base = os.environ.get('GH_CONFIG_DIR') or os.path.join(
        os.environ.get('XDG_CONFIG_HOME') or os.path.join(os.path.expanduser('~'), '.config'), 'gh')
    try:
        with open(os.path.join(base, 'hosts.yml'), encoding='utf-8') as f:
            text = f.read()
    except OSError:
        return ask('gh is not logged in (no hosts file)')
    hosts = re.findall(r'^([^\s#][^:]*):\s*$', text, re.M)
    users = re.findall(r'^\s+user:\s*\S+', text, re.M)
    return found(True, hosts=hosts) if hosts and users else ask('gh is not logged in')


def project_files(project):
    """Return CONTRIBUTING.md and the PR template, each found or asked."""
    contributing = next((p for p in ('CONTRIBUTING.md', '.github/CONTRIBUTING.md', 'docs/CONTRIBUTING.md')
                         if os.path.isfile(os.path.join(project, p))), None)
    template = next((p for p in PR_TEMPLATES if os.path.exists(os.path.join(project, p))), None)
    return {'contributing': found(contributing) if contributing else ask('no CONTRIBUTING.md'),
            'pr_template': found(template) if template else ask('no PR template')}


def commands(project):
    """Return the test and lint commands named by package.json, pyproject.toml, or a Makefile."""
    test, lint = [], []
    try:
        with open(os.path.join(project, 'package.json'), encoding='utf-8') as f:
            scripts = json.load(f).get('scripts') or {}
        test += ['npm test'] if 'test' in scripts else []
        lint += ['npm run lint'] if 'lint' in scripts else []
    except (OSError, ValueError, AttributeError):
        pass
    try:
        import tomllib
        with open(os.path.join(project, 'pyproject.toml'), 'rb') as f:
            tool = tomllib.load(f).get('tool') or {}
        test += ['pytest'] if 'pytest' in tool else []
        lint += ['ruff check .'] if 'ruff' in tool else []
    except (OSError, ValueError, ImportError):
        pass
    try:
        with open(os.path.join(project, 'Makefile'), encoding='utf-8') as f:
            targets = set(re.findall(r'^([A-Za-z0-9_-]+):', f.read(), re.M))
        test += ['make test'] if 'test' in targets else []
        lint += ['make lint'] if 'lint' in targets else []
    except OSError:
        pass
    return {'test': found(test) if test else ask('no test command found'),
            'lint': found(lint) if lint else ask('no lint command found')}


def existing_config(project):
    """Return the three config files with their state (used, missing, or broken), from the resolver."""
    _, report = xelnaga_config.resolve(project)
    return {r['name']: {'path': r['path'], 'state': r['state']} for r in report}


def detect(start):
    """Return every detection for the project at `start`, as one JSON-ready dict."""
    project = xelnaga_config.project_root(start)
    items, main = detect_git(project)
    items['gh_login'] = gh_login()
    items.update(project_files(project))
    items.update(commands(project))
    items['config'] = existing_config(project)
    items['projects_dir'] = found(os.path.dirname(main or project), source='parent of the repo folder')
    return {'project': project, 'items': items}


def main(argv=None):
    """Print the detections as JSON."""
    ap = argparse.ArgumentParser(description='Detect project facts for /xelnaga:setup (read-only).')
    ap.add_argument('--project', default='.')
    args = ap.parse_args(argv)
    print(json.dumps(detect(args.project), indent=2, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
