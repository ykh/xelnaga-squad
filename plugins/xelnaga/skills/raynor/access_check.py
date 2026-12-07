#!/usr/bin/env python3
"""Quick, read-only check that the team can reach the remote tools a task needs.

Some tools (a staging API, a database, a cluster, a log service) sit behind a VPN or a
login. Run this before work that needs them, so a closed VPN or an expired login shows
up in seconds instead of halfway through a task.

The targets come from the Xelnaga config (`access_checks.<env>`):

    { "name": "app",     "url": "${STAGING_URL}/health" }
    { "name": "db",      "tcp": "${DB_HOST}:5432" }
    { "name": "cluster", "command": "kubectl get namespace staging" }

`${VAR}` is read from the environment. The config is `.claude/xelnaga.json` in the project,
else `~/.claude/xelnaga.json`.

Usage:
    python3 access_check.py --env staging [--project DIR] [--config FILE]
                            [--timeout 5] [--json] [NAME ...]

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


def find_config(project, explicit):
    """Return the path of the config file to use, or None.

    Args:
        project: The project folder.
        explicit: A path given with --config, or None.

    Returns:
        The first existing path of: explicit, <project>/.claude/xelnaga.json,
        ~/.claude/xelnaga.json; None when none exists.
    """
    for path in (explicit,
                 os.path.join(project, '.claude', 'xelnaga.json'),
                 os.path.expanduser('~/.claude/xelnaga.json')):
        if path and os.path.isfile(path):
            return path
    return None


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


def run_target(target, timeout):
    """Check one target from the config."""
    name = target.get('name') or '(unnamed)'
    for kind, check in (('url', check_url), ('tcp', check_tcp), ('command', check_command)):
        if kind in target:
            value, missing = expand(str(target[kind]))
            if missing:
                return Result(name, 'not-set-up', 'missing env: ' + ', '.join(missing))
            return check(name, value, timeout)
    return Result(name, 'not-set-up', 'no url, tcp, or command')


def main():
    """Parse the arguments, run the checks, and print one line per target."""
    parser = argparse.ArgumentParser(description='Read-only access check for Xelnaga.')
    parser.add_argument('--env', required=True, help='environment name in access_checks')
    parser.add_argument('--project', default=os.getcwd(), help='project folder')
    parser.add_argument('--config', help='config file (default: project, then user)')
    parser.add_argument('--timeout', type=float, default=5.0)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('names', nargs='*', help='target names (default: all)')
    args = parser.parse_args()

    path = find_config(args.project, args.config)
    if not path:
        print('not-set-up: no Xelnaga config found')
        return 2
    try:
        with open(path, encoding='utf-8') as handle:
            config = json.load(handle)
    except (OSError, json.JSONDecodeError) as err:
        print(f'error: cannot read the config ({type(err).__name__})')
        return 2

    targets = (config.get('access_checks') or {}).get(args.env) or []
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
    results += [run_target(t, args.timeout) for t in targets]

    if args.json:
        print(json.dumps([vars(r) for r in results], indent=2))
    else:
        for r in results:
            print(f'{r.name}: {r.status}' + (f' ({r.detail})' if r.detail else ''))
    return 0 if all(r.status == 'ok' for r in results) else 1


if __name__ == '__main__':
    sys.exit(main())
