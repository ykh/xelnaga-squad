"""Shared helpers for the Xelnaga tests: temp folders, git fixtures, and an isolated environment.

Every test runs with `XELNAGA_USER_CONFIG` pointing into a temp folder, an empty
git global config, and an empty `GH_CONFIG_DIR`, so nothing on the real machine
is read or written (the real ~/.claude/xelnaga.json is never touched).
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, 'plugins', 'xelnaga')
SCRIPTS = os.path.join(PLUGIN, 'scripts')
SETUP = os.path.join(PLUGIN, 'skills', 'setup')
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures')
sys.dont_write_bytecode = True  # no __pycache__ in the plugin folder
sys.path[:0] = [SCRIPTS, SETUP]


class TempCase(unittest.TestCase):
    """A test case with its own temp folder, user-file path, git config, and gh config."""

    def setUp(self):
        """Create the temp folder and point every config path into it."""
        self.tmp = tempfile.mkdtemp(prefix='xel-test-')
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.user_file = os.path.join(self.tmp, 'home', '.claude', 'xelnaga.json')
        gitconfig = os.path.join(self.tmp, 'gitconfig')
        open(gitconfig, 'w').close()
        self.gh_dir = os.path.join(self.tmp, 'gh')
        os.makedirs(self.gh_dir)
        env = {'XELNAGA_USER_CONFIG': self.user_file, 'GIT_CONFIG_GLOBAL': gitconfig,
               'GIT_CONFIG_NOSYSTEM': '1', 'GH_CONFIG_DIR': self.gh_dir}
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        self.addCleanup(self._restore, old)

    @staticmethod
    def _restore(old):
        """Put the environment back as it was."""
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def folder(self, name='repo'):
        """Create and return an empty folder inside the temp folder."""
        path = os.path.join(self.tmp, name)
        os.makedirs(path, exist_ok=True)
        return path

    def repo(self, name='repo', subjects=(), origin=None):
        """Create a git repo with one empty commit per subject, and an optional origin remote."""
        path = self.folder(name)
        git(path, 'init', '-q', '-b', 'main')
        for s in subjects:
            git(path, 'commit', '-q', '--allow-empty', '-m', s)
        if origin:
            git(path, 'remote', 'add', 'origin', origin)
        return path

    def old_git(self):
        """Put a `git` first on PATH that echoes `--path-format=…` back, as git before 2.31 does."""
        bin_dir = self.folder('oldgit')
        real = shutil.which('git')
        with open(os.path.join(bin_dir, 'git'), 'w', encoding='utf-8') as f:
            f.write('#!/bin/sh\nfor a in "$@"; do case "$a" in --path-format=*) echo "$a";; esac; done\n'
                    f'exec "{real}" "$@"\n')
        os.chmod(os.path.join(bin_dir, 'git'), 0o755)
        old = os.environ['PATH']
        os.environ['PATH'] = bin_dir + os.pathsep + old
        self.addCleanup(os.environ.__setitem__, 'PATH', old)

    def put(self, path, data):
        """Write JSON (a dict) or raw text (a str) to `path`, creating folders."""
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(data if isinstance(data, str) else json.dumps(data))

    def put_fixture(self, name, path):
        """Copy a file from tests/fixtures to `path`."""
        os.makedirs(os.path.dirname(path), exist_ok=True)
        shutil.copyfile(os.path.join(FIXTURES, name), path)


def git(path, *args):
    """Run git in `path` with a fixed author; return stdout."""
    return subprocess.run(['git', '-C', path, '-c', 'user.name=Test', '-c', 'user.email=test@example.com',
                           '-c', 'commit.gpgsign=false', *args],
                          capture_output=True, text=True, check=True).stdout


def tree_hash(path):
    """Return one hash over every file's path, bytes, and mtime under `path` (for read-only checks)."""
    h = hashlib.sha256()
    for root, dirs, files in sorted(os.walk(path)):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(root, f)
            h.update(p.encode())
            h.update(str(os.stat(p).st_mtime_ns).encode())
            with open(p, 'rb') as fh:
                h.update(fh.read())
    return h.hexdigest()
