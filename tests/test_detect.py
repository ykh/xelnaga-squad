"""Tests for plugins/xelnaga/skills/setup/detect.py: found or asked, never an error, and read-only."""
import json
import os
import subprocess

from helpers import SETUP, TempCase, git, tree_hash

import detect

CONVENTIONAL = ['feat: add export', 'fix(api): handle timeout', 'docs: update readme', 'chore: bump deps',
                'refactor: split parser', 'test: cover export']
FREE = ['Add export', 'Fixed the timeout', 'update readme', 'More work', 'WIP', 'Clean up']


class TestDetect(TempCase):
    """Each item is found or comes back as a question."""

    def items(self, path):
        return detect.detect(path)['items']

    def full_repo(self):
        repo = self.repo(subjects=CONVENTIONAL, origin='git@github.com:acme/widgets.git')
        git(repo, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/trunk')
        self.put(os.path.join(repo, 'package.json'), {'scripts': {'test': 'jest', 'lint': 'eslint .'}})
        self.put(os.path.join(repo, 'pyproject.toml'), '[tool.pytest.ini_options]\naddopts = "-q"\n\n[tool.ruff]\nline-length = 100\n')
        self.put(os.path.join(repo, 'Makefile'), 'test:\n\tpytest\nlint:\n\truff check .\n')
        self.put(os.path.join(repo, 'CONTRIBUTING.md'), '# Contributing\n')
        self.put(os.path.join(repo, '.github', 'pull_request_template.md'), '## Summary\n')
        return repo

    def test_no_git(self):
        i = self.items(self.folder('plain'))
        for key in ('repo', 'remote', 'base_branch', 'commit_style', 'gh_login', 'contributing', 'pr_template',
                    'test', 'lint'):
            self.assertTrue(i[key].get('ask'), key)
        self.assertEqual(i['projects_dir']['value'], self.tmp)

    def test_git_without_remote(self):
        i = self.items(self.repo(subjects=CONVENTIONAL[:2]))
        self.assertEqual(i['remote']['why'], 'no origin remote')
        self.assertEqual(i['base_branch'], {'value': 'main', 'source': 'local branch'})
        self.assertTrue(i['commit_style']['ask'])  # too few commits to tell

    def test_full_fixture(self):
        repo = self.full_repo()
        i = self.items(repo)
        self.assertEqual(i['repo']['value'], repo)
        self.assertEqual(i['remote']['repo'], 'acme/widgets')
        self.assertEqual(i['base_branch'], {'value': 'trunk', 'source': 'origin/HEAD'})
        self.assertEqual(i['commit_style']['value'], 'conventional')
        self.assertEqual(i['contributing']['value'], 'CONTRIBUTING.md')
        self.assertEqual(i['pr_template']['value'], '.github/pull_request_template.md')
        self.assertEqual(i['test']['value'], ['npm test', 'pytest', 'make test'])
        self.assertEqual(i['lint']['value'], ['npm run lint', 'ruff check .', 'make lint'])
        self.assertEqual(i['projects_dir']['value'], self.tmp)

    def test_free_form_history(self):
        self.assertEqual(self.items(self.repo(subjects=FREE))['commit_style']['value'], 'other')

    def test_mixed_history_asks(self):
        self.assertTrue(self.items(self.repo(subjects=CONVENTIONAL[:3] + FREE[:3]))['commit_style']['ask'])

    def test_gh_logged_out_and_in(self):
        self.assertTrue(detect.gh_login()['ask'])
        self.put(os.path.join(self.gh_dir, 'hosts.yml'), 'github.com:\n    git_protocol: ssh\n    user: someone\n')
        self.assertEqual(detect.gh_login(), {'value': True, 'hosts': ['github.com']})

    def test_existing_and_broken_config(self):
        repo = self.repo()
        self.put(os.path.join(repo, '.claude', 'xelnaga.json'), '{"tracker": ')
        self.put(self.user_file, {'title': 'Founder'})
        cfg = self.items(repo)['config']
        self.assertEqual(cfg['local']['state'], 'missing')
        self.assertTrue(cfg['project']['state'].startswith('broken: '))
        self.assertEqual(cfg['user']['state'], 'used')

    def test_linked_worktree_parent_is_main_parent(self):
        main = self.repo('code/app', subjects=['chore: start'])
        wt = os.path.join(self.tmp, 'trees', 'app-side')
        git(main, 'worktree', 'add', '-q', '-b', 'side', wt)
        self.assertEqual(self.items(wt)['projects_dir']['value'], os.path.join(self.tmp, 'code'))

    def test_main_folder_on_any_git(self):
        main = self.repo('code/app', subjects=['chore: start'])
        wt = os.path.join(self.tmp, 'trees', 'app-side')
        git(main, 'worktree', 'add', '-q', '-b', 'side', wt)
        work = self.folder('elsewhere')  # the process's own folder, never written to
        self.old_git()
        old_cwd = os.getcwd()
        os.chdir(work)
        self.addCleanup(os.chdir, old_cwd)
        for project in (main, wt):
            self.assertEqual(detect.detect_git(project)[1], os.path.realpath(main))
        self.assertEqual(self.items(wt)['projects_dir']['value'], os.path.join(self.tmp, 'code'))
        self.assertEqual(os.listdir(work), [])


class TestReadOnly(TempCase):
    """`detect.py` changes no file in the project and prints valid JSON as a script."""

    def test_no_file_changes(self):
        repo = TestDetect.full_repo(self)
        before = tree_hash(repo)
        r = subprocess.run(['python3', '-I', os.path.join(SETUP, 'detect.py'), '--project', repo],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)['project'], repo)
        self.assertEqual(tree_hash(repo), before)
        self.assertFalse(os.path.exists(self.user_file))
