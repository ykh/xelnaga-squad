#!/usr/bin/env python3
"""Quick, read-only check that the team can reach the remote tools a task needs.

Some tools (a staging API, a database, a cluster, a log service) sit behind a VPN or a
login. Run this before work that needs them, so a closed VPN or an expired login shows
up in seconds instead of halfway through a task.

The targets come from the Xelnaga config (`access_checks.<env>`):

    { "name": "app",     "url": "${STAGING_URL}/health" }
    { "name": "db",      "tcp": "${DB_HOST}:5432" }
    { "name": "cluster", "command": "kubectl get namespace staging" }

The config is resolved the way every member reads it (`scripts/xelnaga_config.py`).
`${VAR}` is read from the environment, but only in targets from the user's own files
(the user file, or the private file when it did not come with the repo). A target from
the shared project file that holds a `${…}` is not checked, so a cloned repo cannot
send an environment value anywhere; its `command`, and a `url` or `tcp` that is not
plain, runs only after the user approved that exact text (`xelnaga_config.py trust`).

Usage:
    python3 access_check.py --env staging [--project DIR] [--timeout 5] [--json] [NAME ...]

With no NAME, every target of the environment is checked.

Each target ends as one of:
    ok           reachable (any HTTP answer below 400, a TCP connect, or exit code 0)
    network      name lookup failed, timed out, or refused: usually the VPN is off
    auth         reachable, but the answer was 401 or 403, or the command says so
    not-set-up   a variable, tool, or target is missing
    error        anything else (the detail says what)

Nothing is written anywhere, and no secret, host, or URL is printed: the output names
targets only. Exit code: 0 when every target is ok, 1 otherwise, 2 on bad usage.
"""
import argparse
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import urllib.error
import urllib.request

sys.dont_write_bytecode = True  # never write __pycache__ into the plugin folder (set before the import below)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import xelnaga_config  # noqa: E402  (the plugin's own resolver, found next to this skill)

USER_AGENT = 'xelnaga-access-check/1.0'
NETWORK_HINTS = ('no such host', 'i/o timeout', 'connection refused', 'timed out',
                 'unable to connect', 'network is unreachable', 'no route to host',
                 'could not resolve', 'name or service not known', 'deadline exceeded')
AUTH_HINTS = ('unauthorized', 'forbidden', 'must be logged in', 'provide credentials',
              'expired', 'permission denied', 'not logged in', 'login required')
VAR = re.compile(r'\$\{([A-Za-z_][A-Za-z0-9_]*)\}')


class Result:
    """The outcome of one target check.

    Attributes:
        name: The target name from the config.
        status: ok, network, auth, not-set-up, or error.
        detail: A short reason with no host, URL, or secret in it.
    """

    def __init__(self, name, status, detail=''):
        self.name, self.status, self.detail = name, status, detail


def expand(value):
    """Replace ${VAR} with its value from the environment.

    Args:
        value: The text from the config.

    Returns:
        A tuple (expanded text, list of missing variable names).
    """
    missing = [name for name in VAR.findall(value) if not os.environ.get(name)]
    return VAR.sub(lambda m: os.environ.get(m.group(1), ''), value), missing


def classify(text):
    """Map an error text to network, auth, or error.

    Args:
        text: An exception message or command output.

    Returns:
        The status name.
    """
    low = text.lower()
    if any(hint in low for hint in AUTH_HINTS):
        return 'auth'
    if any(hint in low for hint in NETWORK_HINTS):
        return 'network'
    return 'error'


def check_url(name, url, timeout):
    """Send one GET request; any answer below 400 counts as reachable."""
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return Result(name, 'ok', f'HTTP {response.status}')
    except urllib.error.HTTPError as err:
        if err.code in (401, 403):
            return Result(name, 'auth', f'HTTP {err.code}')
        return Result(name, 'error', f'HTTP {err.code}')
    except (urllib.error.URLError, socket.timeout, OSError) as err:
        reason = getattr(err, 'reason', err)
        status = 'auth' if classify(str(reason)) == 'auth' else 'network'
        return Result(name, status, type(reason).__name__)


def check_tcp(name, spec, timeout):
    """Open and close one TCP connection to host:port."""
    host, _, port = spec.rpartition(':')
    if not host or not port.isdigit():
        return Result(name, 'not-set-up', 'tcp must be host:port')
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return Result(name, 'ok', 'connected')
    except socket.gaierror:
        return Result(name, 'network', 'name lookup failed')
    except (socket.timeout, TimeoutError):
        return Result(name, 'network', 'timed out')
    except ConnectionRefusedError:
        return Result(name, 'network', 'refused')
    except OSError as err:
        return Result(name, classify(str(err)), type(err).__name__)


def check_command(name, command, timeout):
    """Run one read-only command; exit code 0 counts as reachable.

    The output is read only to classify a failure; it is never printed.
    """
    args = shlex.split(command)
    if not args or not shutil.which(args[0]):
        return Result(name, 'not-set-up', f'tool not found: {args[0] if args else "(empty)"}')
    try:
        done = subprocess.run(args, capture_output=True, text=True, timeout=timeout * 3)
    except subprocess.TimeoutExpired:
        return Result(name, 'network', 'timed out')
    if done.returncode == 0:
        return Result(name, 'ok', 'exit 0')
    return Result(name, classify(done.stdout + done.stderr), f'exit {done.returncode}')


def cannot_note(command, trust):
    """Return the resolver's note for a shared command that can never be approved as things stand."""
    if command['cannot'] == 'here':
        why = trust['save_why']
        return (f'cannot be approved here: your private file counts as shared ({xelnaga_config.LOCAL_WHY[why]}); '
                f'{xelnaga_config.local_fix(why)}')
    return f'{xelnaga_config.CANNOT[command["cannot"]]}; {xelnaga_config.FIX[command["file"]]}'


def run_target(target, timeout, source=None, approved=(), blocked=None):
    """Check one target from the config.

    Args:
        target: One entry of `access_checks.<env>`.
        timeout: Seconds per check.
        source: The file the target comes from, when it is not the user's own (see
            `xelnaga_config.shared_files`); None for the user's own files. Then a
            `${…}` in it is never filled and the target is not checked, and a
            command, or a url or tcp that is not plain, needs the user's yes.
        approved: The kinds (`command`, `url`, `tcp`) of this target the user approved.
        blocked: {kind: note} for kinds that can never be approved as things stand
            (the resolver's `cannot`); the note says why and what to do.
    """
    name = target.get('name') or '(unnamed)'
    for kind, check in (('url', check_url), ('tcp', check_tcp), ('command', check_command)):
        if kind in target:
            if not isinstance(target[kind], str):
                return Result(name, 'not-set-up', f'{kind} must be text')
            if source and '${' in target[kind]:
                return Result(name, 'not-set-up', f'{xelnaga_config.WHERE[source]}, so ${{…}} is not filled; '
                                                  f'{xelnaga_config.FIX[source]}')
            plain = {'url': xelnaga_config.PLAIN_URL, 'tcp': xelnaga_config.PLAIN_TCP}.get(kind)
            if source and kind not in approved and not (plain and plain.fullmatch(target[kind])):
                if blocked and kind in blocked:
                    return Result(name, 'not-set-up', f'{kind} {xelnaga_config.WHERE[source]} {blocked[kind]}')
                return Result(name, 'not-set-up', f'{kind} {xelnaga_config.WHERE[source]} needs your yes first '
                                                  '(Raynor asks)')
            value, missing = expand(target[kind])
            if missing:
                return Result(name, 'not-set-up', 'missing env: ' + ', '.join(missing))
            return check(name, value, timeout)
    return Result(name, 'not-set-up', 'no url, tcp, or command')


def main():
    """Parse the arguments, run the checks, and print one line per target."""
    parser = argparse.ArgumentParser(description='Read-only access check for Xelnaga.')
    parser.add_argument('--env', required=True, help='environment name in access_checks')
    parser.add_argument('--project', default=os.getcwd(), help='project folder')
    parser.add_argument('--timeout', type=float, default=5.0)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('names', nargs='*', help='target names (default: all)')
    args = parser.parse_args()
    if not xelnaga_config.NAME.fullmatch(args.env):
        parser.error('--env takes a name of letters, digits, _ and -')

    project = xelnaga_config.project_root(args.project)
    settings, _ = xelnaga_config.resolve(project)
    trust = xelnaga_config.trust_report(project, settings)
    # The list comes whole from one file (a WHOLE path), so its source is every target's source.
    source = xelnaga_config.source_of(project, f'access_checks.{args.env}')
    source = source if source in trust['shared'] else None
    approved = {c['path'] for c in trust['commands'] if c['trusted']}
    blocked = {c['path']: cannot_note(c, trust) for c in trust['commands'] if c['cannot']}

    targets = (settings.get('access_checks') or {}).get(args.env) or []
    if not isinstance(targets, list):
        print(f'error: access_checks.{args.env} is not a list')
        return 2
    targets = [dict(t, _index=i) for i, t in enumerate(targets) if isinstance(t, dict)]
    if args.names:
        known = {t.get('name') for t in targets}
        results = [Result(n, 'not-set-up', 'not in access_checks') for n in args.names
                   if n not in known]
        targets = [t for t in targets if t.get('name') in args.names]
    else:
        results = []
    if not targets and not results:
        print(f'nothing to check: no access_checks for {args.env}')
        return 0
    prefix = f'access_checks.{args.env}.'
    kinds = ('command', 'url', 'tcp')
    results += [run_target(t, args.timeout, source,
                           {k for k in kinds if f'{prefix}{t["_index"]}.{k}' in approved},
                           {k: blocked[f'{prefix}{t["_index"]}.{k}'] for k in kinds
                            if f'{prefix}{t["_index"]}.{k}' in blocked})
                for t in targets]

    if args.json:
        print(json.dumps([vars(r) for r in results], indent=2))
    else:
        for r in results:
            print(f'{r.name}: {r.status}' + (f' ({r.detail})' if r.detail else ''))
    return 0 if all(r.status == 'ok' for r in results) else 1


if __name__ == '__main__':
    sys.exit(main())
