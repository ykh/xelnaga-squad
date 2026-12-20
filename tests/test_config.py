"""Tests for plugins/xelnaga/scripts/xelnaga_config.py: merge order and rules, broken files, secrets, writes."""
import contextlib
import hashlib
import io
import json
import os
import re
import subprocess

from helpers import PLUGIN, ROOT, TempCase, git

import xelnaga_config as xc


def load(path):
    """Return the JSON in `path`."""
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def fingerprint(path):
    """Return (sha256, mtime) of a file, to show it was not rewritten."""
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest(), os.stat(path).st_mtime_ns


HEX_TOKEN = '3f9a1c0b7d2e4f6a8b0c1d3e5f7a9b1c3d5e7f90'  # 40 hex characters, fake


class ResolveCase(TempCase):
    """Fixture project with the three files from tests/fixtures."""

    def layered(self, local=True, project=True, user=True):
        """Return a new repo with the chosen fixture layers in place (the user file is replaced or removed)."""
        self.count = getattr(self, 'count', 0) + 1
        repo = self.repo(f'repo{self.count}')
        if not user and os.path.exists(self.user_file):
            os.remove(self.user_file)
        if local:
            self.put_fixture('local.json', os.path.join(repo, xc.LOCAL))
        if project:
            self.put_fixture('project.json', os.path.join(repo, xc.PROJECT))
        if user:
            self.put_fixture('user.json', self.user_file)
        return repo

    def run_cli(self, *args):
        """Run the resolver's main() and return (exit status, stdout, stderr)."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = xc.main(list(args))
        return code, out.getvalue(), err.getvalue()


class TestOrder(ResolveCase):
    """Local → project → user → defaults; a missing key falls through."""

    def test_key_only_in_each_layer(self):
        s, _ = xc.resolve(self.layered())
        self.assertEqual((s['only_local'], s['only_project'], s['only_user']), ('l', 'p', 'u'))
        self.assertEqual(s['workspace'], 'ai_workspace')  # from the defaults

    def test_same_key_in_all_three(self):
        self.assertEqual(xc.resolve(self.layered())[0]['same'], 'local')
        self.assertEqual(xc.resolve(self.layered(local=False))[0]['same'], 'project')
        self.assertEqual(xc.resolve(self.layered(local=False, project=False))[0]['same'], 'user')

    def test_report_states(self):
        _, report = xc.resolve(self.layered(project=False))
        self.assertEqual([(r['name'], r['state']) for r in report],
                         [('local', 'used'), ('project', 'missing'), ('user', 'used')])

    def test_user_file_override(self):
        self.assertEqual(xc.user_file(), self.user_file)


class TestMergeRules(ResolveCase):
    """Whole objects for connection-like settings, key by key for the rest, lists replace, empty wins."""

    def setUp(self):
        super().setUp()
        self.s, _ = xc.resolve(self.layered())

    def test_tracker_whole_from_highest(self):
        self.assertEqual(self.s['tracker'], {'type': 'jira', 'jira': {'site': 'project.atlassian.net'}})

    def test_hook_whole(self):
        self.assertEqual(self.s['hooks']['e2e'], {'command': 'project-e2e'})

    def test_environment_whole_default_key_by_key(self):
        self.assertEqual(self.s['environments']['list']['staging'], {'health': ['https://project/health']})
        self.assertEqual(self.s['environments']['default'], 'staging')

    def test_access_check_env_whole(self):
        self.assertEqual(self.s['access_checks']['staging'], [{'name': 'project', 'tcp': 'db:5432'}])

    def test_preferences_key_by_key(self):
        self.assertEqual(self.s['git'], {'branch_pattern': '<type>/<key>-<short-description>',
                                         'commit_style': 'conventional', 'ai_attribution': False,
                                         'base_branch': 'develop'})

    def test_lists_replace_and_empty_wins(self):
        self.assertEqual(self.s['principles'], [])
        self.assertEqual(self.s['language'], '')

    def test_list_replaces_not_joins(self):
        s, _ = xc.resolve(self.layered(local=False))
        self.assertEqual(s['principles'], ['project principle'])


class TestDefaults(ResolveCase):
    """No config at all behaves as 0.1.0."""

    def test_no_config(self):
        repo = self.repo()
        s, report = xc.resolve(repo)
        self.assertTrue(all(r['state'] == 'missing' for r in report))
        self.assertEqual(s['title'], 'CTO')
        self.assertEqual(s['language'], 'plain English')
        self.assertIs(s['git']['ai_attribution'], False)
        self.assertEqual(s['git']['commit_style'], 'auto')
        self.assertEqual(s['workspace'], 'ai_workspace')
        self.assertEqual(s['tracker'], {'type': 'text'})
        self.assertEqual(xc.ticket_folder(repo, s, 'NO-TICKET-demo'),
                         os.path.join(repo, 'ai_workspace', 'xelnaga', 'NO-TICKET-demo') + os.sep)
        self.assertEqual(xc.config_line(report, s, repo),
                         'Config: defaults (no config file) · tracker text · hooks: none set; e2e, deploy, eval_data not set')

    def test_cli_resolve_json(self):
        repo = self.repo()
        code, out, _ = self.run_cli('resolve', '--project', repo, '--key', 'K-1', '--json')
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)['ticket_folder'].endswith(os.path.join('ai_workspace', 'xelnaga', 'K-1') + os.sep))

    def test_config_line_names_files(self):
        repo = self.layered()
        s, report = xc.resolve(repo)
        line = xc.config_line(report, s, repo)
        self.assertIn('.claude/xelnaga.local.json', line)
        self.assertIn('.claude/xelnaga.json', line)
        self.assertIn(self.user_file, line)
        self.assertIn('hooks: e2e set; deploy, eval_data not set', line)


class TestBroken(ResolveCase):
    """A broken file is named, skipped, and never rewritten."""

    def check_broken(self, which):
        repo = self.layered()
        path = dict(xc.files(repo))[which]
        self.put_fixture('broken.json', path)
        before = fingerprint(path)
        s, report = xc.resolve(repo)
        state = {r['name']: r['state'] for r in report}
        self.assertTrue(state[which].startswith('broken: '), state)
        self.assertNotEqual(s.get('title'), 'Broken')
        code, out, _ = self.run_cli('resolve', '--project', repo)
        self.assertEqual(code, 0)
        self.assertIn('skipped', out)
        with self.assertRaises(xc.Refused):
            xc.write(repo, which, [('title', 'Lead')] if which != 'project' else [('git.commit_style', 'auto')])
        after = fingerprint(path)
        self.assertEqual(before, after)
        return s

    def test_broken_local(self):
        s = self.check_broken('local')
        self.assertEqual(s['same'], 'project')

    def test_broken_project(self):
        s = self.check_broken('project')
        self.assertEqual(s['tracker']['jira']['site'], 'user.atlassian.net')

    def test_broken_user(self):
        s = self.check_broken('user')
        self.assertEqual(s['title'], 'CTO')


class TestSecrets(ResolveCase):
    """`${VAR}` is never expanded; secret-looking literals are hidden; secrets are never written."""

    def test_var_not_expanded_literal_hidden(self):
        repo = self.repo()
        self.put_fixture('token.json', os.path.join(repo, xc.PROJECT))
        os.environ['XEL_TEST_TOKEN'] = 'fake-value-should-never-print-0000'
        self.addCleanup(os.environ.pop, 'XEL_TEST_TOKEN', None)
        code, out, _ = self.run_cli('resolve', '--project', repo)
        self.assertEqual(code, 0)
        self.assertIn('${XEL_TEST_TOKEN}', out)
        self.assertNotIn('fake-value-should-never-print', out)
        self.assertNotIn('plain-text-password-1234', out)
        self.assertIn('<hidden>', out)

    def test_write_refuses_secrets(self):
        repo = self.repo()
        for bad in ('Remember my API key FAKE-TOKEN-0000-not-real', 'token: ghp_abcdefghijklmnop1234',
                    HEX_TOKEN):
            with self.assertRaises(xc.Refused):
                xc.write(repo, 'local', principle=bad)
        with self.assertRaises(xc.Refused):
            xc.write(repo, 'project', [('tracker.jira.site', 'sk-livekey1234567890')])
        xc.write(repo, 'project', [('tracker.jira.site', '${JIRA_SITE}')])
        self.assertFalse(os.path.exists(os.path.join(repo, xc.LOCAL)))


class TestWrite(ResolveCase):
    """Scope, values, principles cap, unknown keys kept, dry run."""

    def test_scope_enforced(self):
        repo = self.repo()
        with self.assertRaisesRegex(xc.Refused, 'user or local'):
            xc.write(repo, 'project', [('title', 'Founder')])
        with self.assertRaisesRegex(xc.Refused, 'not a setting'):
            xc.write(repo, 'user', [('review.skip', True)])
        with self.assertRaises(xc.Refused):
            xc.write(repo, 'user', [('setup', 'defaults')])

    def test_values_checked(self):
        repo = self.repo()
        for key, value in (('git.commit_style', 'gitmoji'), ('git.ai_attribution', 'yes'),
                           ('title', ''), ('title', 'x' * 41), ('setup', 'never')):
            with self.assertRaises(xc.Refused, msg=(key, value)):
                xc.write(repo, 'local', [(key, value)])

    def test_keeps_unknown_keys_and_others(self):
        repo = self.repo()
        xc.exclude_local(repo)  # the user's own private file, as setup leaves it
        self.put(os.path.join(repo, xc.LOCAL), {'x_custom': 1, 'title': 'Founder', 'language': 'German'})
        xc.write(repo, 'local', [('title', 'Lead')])
        data = load(os.path.join(repo, xc.LOCAL))
        self.assertEqual(data, {'x_custom': 1, 'title': 'Lead', 'language': 'German'})

    def test_dry_run_writes_nothing(self):
        repo = self.repo()
        before, after, _ = xc.write(repo, 'user', [('title', 'Founder')], dry_run=True)
        self.assertEqual((before, after), ({}, {'title': 'Founder'}))
        self.assertFalse(os.path.exists(self.user_file))

    def test_principles_capped(self):
        repo = self.repo()
        for i in range(xc.PRINCIPLES_MAX):
            xc.write(repo, 'user', principle=f'principle {i}')
        with self.assertRaisesRegex(xc.Refused, 'at most'):
            xc.write(repo, 'user', principle='one too many')
        with self.assertRaises(xc.Refused):
            xc.write(self.repo('other'), 'user', principle='p' * (xc.PRINCIPLE_LEN + 1))

    def test_user_file_goes_to_override_only(self):
        xc.write(self.repo(), 'user', [('title', 'Founder'), ('git.commit_style', 'conventional')])
        self.assertEqual(load(self.user_file), {'title': 'Founder', 'git': {'commit_style': 'conventional'}})

    def test_cli_write_and_refusal(self):
        repo = self.repo()
        code, out, _ = self.run_cli('write', '--project', repo, '--file', 'local', '--set', 'git.ai_attribution=true')
        self.assertEqual(code, 0)
        self.assertIn('git.ai_attribution: (not set) → true', out)
        code, _, err = self.run_cli('write', '--project', repo, '--file', 'project', '--set', 'title=Founder')
        self.assertEqual(code, 1)
        self.assertIn('refused:', err)


class TestPrivateFile(ResolveCase):
    """The private file is ignored through the exclude file before it exists; never staged."""

    def assert_private(self, repo):
        self.assertFalse(os.path.exists(os.path.join(repo, xc.LOCAL)))
        before_gitignore = os.path.exists(os.path.join(repo, '.gitignore'))
        _, _, note = xc.write(repo, 'local', [('setup', 'defaults')])
        self.assertIn('added /.claude/xelnaga.local.json', note)
        exclude = os.path.join(repo, git(repo, 'rev-parse', '--git-path', 'info/exclude').strip())
        with open(exclude, encoding='utf-8') as f:
            self.assertIn('/.claude/xelnaga.local.json\n', f.read())
        self.assertEqual(git(repo, 'status', '--porcelain', '--untracked-files=all'), '')
        self.assertNotIn('xelnaga.local.json', git(repo, 'add', '-A', '--dry-run'))
        self.assertEqual(os.path.exists(os.path.join(repo, '.gitignore')), before_gitignore)
        _, _, note = xc.write(repo, 'local', [('title', 'Lead')])
        self.assertEqual(note, 'git: already ignored')
        return exclude

    def test_repo(self):
        self.assert_private(self.repo(subjects=['chore: start']))

    def test_linked_worktree_uses_common_exclude(self):
        main = self.repo(subjects=['chore: start'])
        wt = os.path.join(self.tmp, 'wt')
        git(main, 'worktree', 'add', '-q', '-b', 'side', wt)
        exclude = self.assert_private(wt)
        self.assertTrue(exclude.startswith(os.path.join(main, '.git', 'info')), exclude)

    def test_outside_git(self):
        folder = self.folder('plain')
        with self.assertRaises(xc.Refused) as cm:  # git cannot tell whether it came with the repo
            xc.write(folder, 'local', [('setup', 'defaults')])
        self.assertIn('git cannot tell', str(cm.exception))
        self.assertFalse(os.path.exists(os.path.join(folder, xc.LOCAL)))


class TestDocsAgree(TempCase):
    """`config.md` lists every key the resolver knows, with a scope; the example's keys are documented."""

    def setUp(self):
        super().setUp()
        with open(os.path.join(PLUGIN, 'playbooks', 'config.md'), encoding='utf-8') as f:
            text = f.read()
        self.rows = {m.group(1): m.group(2) for m in re.finditer(r'^\| `([^`]+)`[^|]*\| [^|]*\| ([^|]+) \|', text, re.M)}

    def documented(self, key):
        return any(r == key or r.startswith(key + '.') or key.startswith(r.split('.*')[0].split('.<')[0] + '.')
                   or r.split(' ')[0] == key for r in self.rows)

    def test_every_scope_key_documented(self):
        for key in xc.SCOPES:
            self.assertTrue(self.documented(key), key)

    def test_scopes_match(self):
        for key in ('title', 'language', 'principles', 'projects_dir', 'setup', 'git.commit_style', 'git.ai_attribution'):
            self.assertEqual(tuple(s.strip() for s in self.rows[key].split(',')), xc.SCOPES[key], key)

    def test_example_keys_documented(self):
        example = load(os.path.join(PLUGIN, 'config', 'xelnaga.example.json'))
        for key in example:
            if key != 'version':
                self.assertTrue(self.documented(key), key)

    def test_docs_say_how_to_run_tests(self):
        with open(os.path.join(ROOT, 'docs', 'configuration.md'), encoding='utf-8') as f:
            self.assertIn('python3 -B -m unittest discover -s tests', f.read())
        with open(os.path.join(ROOT, 'README.md'), encoding='utf-8') as f:
            self.assertIn('(docs/configuration.md)', f.read())


class TestScriptRuns(TempCase):
    """The resolver runs as a script with `python3 -I` (as members call it)."""

    def test_isolated_run(self):
        repo = self.repo()
        r = subprocess.run(['python3', '-I', os.path.join(PLUGIN, 'scripts', 'xelnaga_config.py'), 'resolve',
                            '--project', repo], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('Config: defaults', r.stdout)


class TestPrinciplesAndObjectWrites(ResolveCase):
    """Principles are capped on read and saved once; long hyphenated values are not secrets;
    one field of a whole object keeps the rest; an empty object changes nothing."""

    def test_principles_capped_on_read(self):
        repo = self.repo()
        items = [f'principle {i}' for i in range(11)] + ['p' * 250, 'Remember my API key FAKE-TOKEN-0000-not-real']
        self.put(os.path.join(repo, xc.PROJECT), {'principles': items})
        s, report = xc.resolve(repo)
        self.assertEqual(s['principles'], items[:10])
        self.assertTrue(xc.config_line(report, s, repo).endswith(
            ' · principles: 10 (.claude/xelnaga.json; 13, 3 dropped)'))

    def test_principles_count_on_config_line(self):
        repo = self.repo()
        self.put(self.user_file, {'principles': ['Keep pull requests small']})
        s, report = xc.resolve(repo)
        self.assertIn(' · principles: 1 (', xc.config_line(report, s, repo))
        self.put(self.user_file, {'title': 'Founder'})
        s, report = xc.resolve(repo)
        self.assertNotIn('principles', xc.config_line(report, s, repo))

    def test_long_hyphenated_values_are_not_secrets(self):
        repo = self.repo()
        command = 'npx playwright test --project=checkout-flow-regression-suite-chromium'
        self.put(os.path.join(repo, xc.PROJECT), {'hooks': {'e2e': {'command': command}, 'deploy': {'command': HEX_TOKEN}}})
        code, out, _ = self.run_cli('resolve', '--project', repo, '--json')
        settings = json.loads(out)['settings']
        self.assertEqual(settings['hooks']['e2e']['command'], command)
        self.assertEqual(settings['hooks']['deploy']['command'], '<hidden>')
        self.assertNotIn(HEX_TOKEN, out)
        folder = '/home/u/dev/client-projects-for-the-acme-corporation'
        xc.write(repo, 'user', [('projects_dir', folder)])
        self.assertEqual(load(self.user_file)['projects_dir'], folder)
        with self.assertRaises(xc.Refused):
            xc.write(repo, 'user', [('projects_dir', HEX_TOKEN)])

    def test_field_of_whole_object_keeps_the_rest(self):
        repo = self.repo()
        full = {'type': 'jira', 'jira': {'site': 'acme.atlassian.net', 'projects': ['ABC']}}
        self.put(os.path.join(repo, xc.PROJECT), {'tracker': full})
        _, after, _ = xc.write(repo, 'local', [('tracker.jira.projects', ['XYZ'])], dry_run=True)
        self.assertEqual(after['tracker'], {'type': 'jira', 'jira': {'site': 'acme.atlassian.net', 'projects': ['XYZ']}})
        code, out, _ = self.run_cli('write', '--project', repo, '--file', 'local', '--set', 'tracker.jira.projects=["XYZ"]')
        self.assertEqual(code, 0)
        self.assertIn('  tracker: (not set) → {"type": "jira"', out)
        s, report = xc.resolve(repo)
        self.assertEqual(s['tracker'], after['tracker'])
        self.assertIn('tracker jira', xc.config_line(report, s, repo))

    def test_field_of_existing_object_changes_only_that_field(self):
        repo = self.repo()
        self.put(os.path.join(repo, xc.PROJECT), {'tracker': {'type': 'jira', 'jira': {'site': 'a.atlassian.net'}}})
        xc.exclude_local(repo)
        self.put(os.path.join(repo, xc.LOCAL), {'tracker': {'type': 'github', 'github': {'repo': 'acme/w'}}})
        _, after, _ = xc.write(repo, 'local', [('tracker.github.repo', 'acme/x')], dry_run=True)
        self.assertEqual(after['tracker'], {'type': 'github', 'github': {'repo': 'acme/x'}})

    def test_duplicate_principle_saved_once(self):
        repo = self.repo()
        xc.write(repo, 'user', principle='Keep pull requests small')
        before, after, note = xc.write(repo, 'user', principle='Keep pull requests small ')
        self.assertEqual(before, after)
        self.assertEqual(note, 'principle already saved')
        self.assertEqual(load(self.user_file)['principles'], ['Keep pull requests small'])

    def test_empty_object_changes_nothing_named_hook_switches_off(self):
        repo = self.repo()
        self.put(os.path.join(repo, xc.PROJECT), {'hooks': {'e2e': {'command': 'make e2e'}}, 'git': {'base_branch': 'dev'}})
        self.put(os.path.join(repo, xc.LOCAL), {'hooks': {}, 'git': {}})
        s, _ = xc.resolve(repo)
        self.assertEqual((s['hooks']['e2e'], s['git']['base_branch']), ({'command': 'make e2e'}, 'dev'))
        self.put(os.path.join(repo, xc.LOCAL), {'hooks': {'e2e': {}}})
        s, _ = xc.resolve(repo)
        self.assertEqual(s['hooks']['e2e'], {})


class TestReferencesAndLowerFiles(ResolveCase):
    """A literal secret next to a `${VAR}` is refused; a whole object is copied only from lower
    files; `setup=done` goes to the private file."""

    FAKE_TOKEN = 'ghp_FAKEtoken0000notreal'

    def test_secret_next_to_reference_is_refused_and_hidden(self):
        repo = self.repo()
        command = f'curl -H "Authorization: token {self.FAKE_TOKEN}" ${{API_URL}}/run'
        with self.assertRaises(xc.Refused):
            xc.write(repo, 'project', [('hooks.e2e.command', command)])
        with self.assertRaises(xc.Refused):
            xc.write(repo, 'user', principle='use password Hunter22secret! with ${X}')
        self.put(os.path.join(repo, xc.PROJECT), {'hooks': {'e2e': {'command': command}}})
        code, out, _ = self.run_cli('resolve', '--project', repo, '--json')
        self.assertEqual(json.loads(out)['settings']['hooks']['e2e']['command'], '<hidden>')
        self.assertNotIn(self.FAKE_TOKEN, out)

    def test_references_alone_are_written_and_shown(self):
        repo = self.repo()
        xc.write(repo, 'project', [('hooks.e2e.command', 'make e2e ${ARGS}'), ('tracker.jira.token', '${JIRA_TOKEN}')])
        s, _ = xc.resolve(repo)
        self.assertEqual(xc.masked(s)['hooks']['e2e']['command'], 'make e2e ${ARGS}')
        self.assertEqual(xc.masked(s)['tracker']['jira']['token'], '${JIRA_TOKEN}')
        self.assertEqual(xc.masked({'token': 'x ${JIRA_TOKEN}'}), {'token': '<hidden>'})

    def test_project_write_takes_nothing_from_the_local_file(self):
        repo = self.repo()
        self.put(os.path.join(repo, xc.LOCAL), {
            'tracker': {'type': 'jira', 'jira': {'site': 'private.atlassian.net', 'projects': ['SECRETPROJ']}},
            'hooks': {'e2e': {'command': '/home/me/private/run.sh'}}})
        _, after, _ = xc.write(repo, 'project', [('tracker.jira.board', 12)], dry_run=True)
        self.assertEqual(after['tracker'], {'type': 'text', 'jira': {'board': 12}})
        _, after, _ = xc.write(repo, 'project', [('hooks.e2e.timeout', 600)], dry_run=True)
        self.assertNotIn('private', json.dumps(after))

    def test_user_write_takes_nothing_from_the_project_file(self):
        repo = self.repo()
        self.put(os.path.join(repo, xc.PROJECT), {'tracker': {'type': 'linear', 'linear': {'team': 'ENG'}}})
        xc.write(repo, 'user', [('tracker.jira.site', 'me.atlassian.net')])
        self.assertEqual(load(self.user_file)['tracker'], {'type': 'text', 'jira': {'site': 'me.atlassian.net'}})

    def test_setup_done_is_written_to_the_private_file(self):
        repo = self.repo()
        xc.write(repo, 'local', [('setup', 'done')])
        self.assertEqual(load(os.path.join(repo, xc.LOCAL)), {'setup': 'done'})
        _, report = xc.resolve(repo)
        self.assertEqual({r['name']: r['state'] for r in report}['local'], 'used')
        with self.assertRaises(xc.Refused):
            xc.write(repo, 'local', [('setup', 'later')])
        with self.assertRaises(xc.Refused):
            xc.write(repo, 'project', [('setup', 'done')])


class TestReferenceNames(ResolveCase):
    """Only a plain `${NAME}` is a reference; a literal inside the braces is still checked."""

    FAKE_TOKEN = 'ghp_FAKEtoken0000notreal'

    def test_shell_default_with_a_token_is_refused_and_hidden(self):
        repo = self.repo()
        command = f'curl -H "Authorization: token ${{GH_TOKEN:-{self.FAKE_TOKEN}}}" https://x/run'
        with self.assertRaises(xc.Refused):
            xc.write(repo, 'project', [('hooks.e2e.command', command)])
        self.put(os.path.join(repo, xc.PROJECT), {'hooks': {'e2e': {'command': command}}})
        code, out, _ = self.run_cli('resolve', '--project', repo, '--json')
        self.assertEqual(json.loads(out)['settings']['hooks']['e2e']['command'], '<hidden>')
        self.assertNotIn(self.FAKE_TOKEN, out)

    def test_token_used_as_the_name_is_refused_and_hidden(self):
        repo = self.repo()
        value = '${' + self.FAKE_TOKEN + '}'
        with self.assertRaises(xc.Refused):
            xc.write(repo, 'project', [('tracker.jira.token', value)])
        self.assertEqual(xc.masked({'token': value}), {'token': '<hidden>'})
        self.assertEqual(xc.masked({'note': value}), {'note': '<hidden>'})

    def test_plain_references_are_still_written_and_shown(self):
        repo = self.repo()
        xc.write(repo, 'project', [('hooks.e2e.command', 'make e2e ${ARGS}'), ('tracker.jira.token', '${JIRA_TOKEN}')])
        code, out, _ = self.run_cli('resolve', '--project', repo, '--json')
        settings = json.loads(out)['settings']
        self.assertEqual(settings['hooks']['e2e']['command'], 'make e2e ${ARGS}')
        self.assertEqual(settings['tracker']['jira']['token'], '${JIRA_TOKEN}')


class TestTrackerTypes(ResolveCase):
    """Linear as a tracker type, and the user's own description of another tracker."""

    def test_linear_tracker_is_written_and_resolved(self):
        repo = self.repo()
        xc.write(repo, 'project', [('tracker.type', 'linear'), ('tracker.linear.team', 'ENG')])
        self.assertEqual(load(os.path.join(repo, xc.PROJECT))['tracker'], {'type': 'linear', 'linear': {'team': 'ENG'}})
        s, report = xc.resolve(repo)
        self.assertEqual(s['tracker'], {'type': 'linear', 'linear': {'team': 'ENG'}})
        self.assertIn('tracker linear', xc.config_line(report, s, repo))

    def test_unknown_tracker_type_and_bad_team_are_refused(self):
        repo = self.repo()
        for key, value in (('tracker.type', 'youtrack'), ('tracker.linear.team', ''), ('tracker.linear.team', 'x' * 41),
                           ('tracker', {'type': 'trello'}), ('tracker', 'linear')):
            with self.assertRaises(xc.Refused, msg=f'{key}={value!r}'):
                xc.write(repo, 'project', [(key, value)])
        self.assertFalse(os.path.exists(os.path.join(repo, xc.PROJECT)))

    def test_tracker_description_is_one_short_line_never_a_secret(self):
        repo = self.repo()
        text = 'YouTrack, project ABC, we paste tickets'
        xc.write(repo, 'user', [('tracker.type', 'text'), ('tracker.description', text)])
        s, _ = xc.resolve(repo)
        self.assertEqual(s['tracker'], {'type': 'text', 'description': text})
        for bad in ('x' * 201, 'two\nlines', 'YouTrack, token ghp_FAKEtoken0000notreal'):
            with self.assertRaises(xc.Refused, msg=bad):
                xc.write(repo, 'user', [('tracker.description', bad)])
        with self.assertRaises(xc.Refused):
            xc.write(repo, 'user', [('tracker', {'type': 'text', 'description': 'x' * 201})])
        self.assertEqual(load(self.user_file)['tracker'], {'type': 'text', 'description': text})


class TestTrackerTypeChange(ResolveCase):
    """A tracker-type change starts a new tracker; every checked setting is checked
    however it is written."""

    def test_type_change_drops_the_old_tool_fields(self):
        repo = self.repo()
        project = os.path.join(repo, xc.PROJECT)
        xc.write(repo, 'project', [('tracker.type', 'jira'), ('tracker.jira.site', 'acme.atlassian.net')])
        xc.write(repo, 'project', [('tracker.type', 'text'), ('tracker.description', 'YouTrack, project ABC, we paste tickets')])
        self.assertEqual(load(project)['tracker'], {'type': 'text', 'description': 'YouTrack, project ABC, we paste tickets'})
        code, out, _ = self.run_cli('write', '--project', repo, '--file', 'project', '--dry-run',
                                    '--set', 'tracker.type=linear', '--set', 'tracker.linear.team=ENG')
        self.assertEqual(code, 0)
        self.assertIn('  tracker: {"type": "text", "description": "YouTrack', out)
        self.assertIn('→ {"type": "linear", "linear": {"team": "ENG"}}', out)
        xc.write(repo, 'project', [('tracker.linear.team', 'ENG'), ('tracker.type', 'linear')])
        self.assertEqual(load(project)['tracker'], {'type': 'linear', 'linear': {'team': 'ENG'}})

    def test_same_type_keeps_the_other_fields(self):
        repo = self.repo()
        xc.write(repo, 'project', [('tracker.type', 'jira'), ('tracker.jira.site', 'acme.atlassian.net')])
        xc.write(repo, 'project', [('tracker.type', 'jira'), ('tracker.jira.projects', ['ABC'])])
        self.assertEqual(load(os.path.join(repo, xc.PROJECT))['tracker'],
                         {'type': 'jira', 'jira': {'site': 'acme.atlassian.net', 'projects': ['ABC']}})

    def test_checks_run_for_objects_and_deeper_keys(self):
        repo = self.repo()
        for key, value in (('tracker.linear', {'team': 'x' * 100}),
                           ('tracker.linear.team.name', 'ENG'),
                           ('tracker', {'type': 'linear', 'linear': {'team': 'x' * 41}}),
                           ('tracker.description.text', 'YouTrack'),
                           ('tracker', {'type': 'text', 'description': 'token ghp_FAKEtoken0000notreal'})):
            with self.assertRaises(xc.Refused, msg=f'{key}={value!r}'):
                xc.write(repo, 'project', [(key, value)])
        self.assertFalse(os.path.exists(os.path.join(repo, xc.PROJECT)))
        xc.write(repo, 'project', [('tracker.linear', {'team': 'ENG'}), ('tracker.type', 'linear')])
        self.assertEqual(load(os.path.join(repo, xc.PROJECT))['tracker'], {'type': 'linear', 'linear': {'team': 'ENG'}})


class TestJiraShape(ResolveCase):
    """The Jira site is a host and the projects are a list of keys."""

    def test_jira_site_is_the_host_only(self):
        repo = self.repo()
        for site in ('https://acme.atlassian.net', 'acme.atlassian.net/jira/for-you', 'acme .atlassian.net'):
            with self.assertRaises(xc.Refused, msg=site):
                xc.write(repo, 'project', [('tracker.type', 'jira'), ('tracker.jira.site', site)])
        self.assertFalse(os.path.exists(os.path.join(repo, xc.PROJECT)))
        xc.write(repo, 'project', [('tracker.type', 'jira'), ('tracker.jira.site', 'acme.atlassian.net')])
        self.assertEqual(load(os.path.join(repo, xc.PROJECT))['tracker']['jira'], {'site': 'acme.atlassian.net'})

    def test_jira_projects_is_a_list_of_keys(self):
        repo = self.repo()
        for value in ('ABC', ['ABC-1'], ['AB C'], [''], [1]):
            with self.assertRaises(xc.Refused, msg=repr(value)):
                xc.write(repo, 'project', [('tracker.type', 'jira'), ('tracker.jira.projects', value)])
        code, _, err = self.run_cli('write', '--project', repo, '--file', 'project', '--dry-run',
                                    '--set', 'tracker.jira.projects=ABC')
        self.assertNotEqual(code, 0)
        self.assertIn('list of project keys', err)
        xc.write(repo, 'project', [('tracker.type', 'jira'), ('tracker.jira.projects', ['ABC', 'VUE'])])
        self.assertEqual(load(os.path.join(repo, xc.PROJECT))['tracker']['jira'], {'projects': ['ABC', 'VUE']})


class TestEstimates(ResolveCase):
    """The estimates keys, the refusal that names the lower file, and the Linear team key."""

    def project(self, repo):
        return load(os.path.join(repo, xc.PROJECT))

    def test_defaults_and_one_field_write(self):
        repo = self.repo()
        settings, _ = xc.resolve(repo)
        self.assertEqual(settings['estimates'], {'who': 'dev+qa', 'scale': [1, 2, 3, 5, 8]})
        xc.write(repo, 'project', [('estimates.who', 'one')])
        self.assertEqual(self.project(repo)['estimates'], {'who': 'one', 'scale': [1, 2, 3, 5, 8]})

    def test_bad_values_refused(self):
        repo = self.repo()
        for key, value in (('estimates.who', 'both'), ('estimates.scale', 'months'), ('estimates.scale', []),
                           ('estimates.scale', [1]), ('estimates.scale', [3, 2]), ('estimates.scale', [1, 1, 2]),
                           ('estimates.scale', ['XS', 'XS']), ('estimates.scale', [1, 'S']),
                           ('estimates.scale', [True, False]), ('estimates.scale', ['a very long label']),
                           ('estimates.split_at', 13), ('estimates', {'scale': 'days', 'split_at': 'L'}),
                           ('estimates', {'scale': ['S', 'M', 'L'], 'split_at': 'XL'}), ('estimates', 'off')):
            with self.assertRaises(xc.Refused, msg=f'{key}={value!r}'):
                xc.write(repo, 'project', [(key, value)])
        self.assertFalse(os.path.exists(os.path.join(repo, xc.PROJECT)))

    def test_good_values_saved(self):
        repo = self.repo()
        xc.write(repo, 'project', [('estimates.scale', ['XS', 'S', 'M', 'L', 'XL']), ('estimates.split_at', 'L')])
        self.assertEqual(self.project(repo)['estimates'],
                         {'who': 'dev+qa', 'scale': ['XS', 'S', 'M', 'L', 'XL'], 'split_at': 'L'})
        xc.write(repo, 'user', [('estimates', {'who': 'one', 'scale': 'days', 'split_at': 5})])
        self.assertEqual(load(self.user_file)['estimates'], {'who': 'one', 'scale': 'days', 'split_at': 5})

    def test_new_scale_drops_the_old_split(self):
        repo = self.repo()
        xc.write(repo, 'project', [('estimates.split_at', 5)])
        xc.write(repo, 'project', [('estimates.scale', ['S', 'M', 'L'])])
        self.assertEqual(self.project(repo)['estimates'], {'who': 'dev+qa', 'scale': ['S', 'M', 'L']})
        xc.write(repo, 'project', [('estimates.scale', 'days'), ('estimates.split_at', 3)])
        self.assertEqual(self.project(repo)['estimates'], {'who': 'dev+qa', 'scale': 'days', 'split_at': 3})
        xc.write(repo, 'project', [('estimates.who', 'none')])  # same scale: the split stays
        self.assertEqual(self.project(repo)['estimates'], {'who': 'none', 'scale': 'days', 'split_at': 3})

    def test_estimates_come_whole_from_one_file(self):
        repo = self.repo()
        self.put(self.user_file, {'estimates': {'scale': ['S', 'M', 'L'], 'split_at': 'L'}})
        self.put(os.path.join(repo, xc.PROJECT), {'estimates': {'who': 'one'}})
        settings, _ = xc.resolve(repo)
        self.assertEqual(settings['estimates'], {'who': 'one'})  # missing keys take their defaults

    def test_refusal_names_the_lower_file(self):
        repo = self.repo()
        self.put(self.user_file, {'tracker': {'type': 'jira', 'jira': {'projects': 'USR'}}})
        with self.assertRaises(xc.Refused) as cm:
            xc.write(repo, 'project', [('tracker.jira.site', 'acme.atlassian.net')])
        self.assertIn(f'the user file ({self.user_file})', str(cm.exception))
        self.assertIn('fix it there, or set it in this write', str(cm.exception))
        xc.write(repo, 'project', [('tracker.jira.site', 'acme.atlassian.net'), ('tracker.jira.projects', ['ABC'])])
        with self.assertRaises(xc.Refused) as cm:  # a value set in this write names no other file
            xc.write(repo, 'project', [('tracker.jira.projects', 'ABC')])
        self.assertNotIn('comes from', str(cm.exception))

    def test_linear_team_is_a_key(self):
        repo = self.repo()
        with self.assertRaises(xc.Refused):
            xc.write(repo, 'project', [('tracker.type', 'linear'), ('tracker.linear.team', 'ENG-123')])
        xc.write(repo, 'project', [('tracker.type', 'linear'), ('tracker.linear.team', 'ENG')])
        self.assertEqual(self.project(repo)['tracker'], {'type': 'linear', 'linear': {'team': 'ENG'}})


class TestEstimateGuards(ResolveCase):
    """The dry run shows a dropped key; estimates refuse booleans and unknown keys;
    a refusal names the lower file for estimates too."""

    def test_dry_run_shows_the_dropped_split(self):
        repo = self.repo()
        self.put(os.path.join(repo, xc.PROJECT), {'estimates': {'scale': [1, 2, 3, 5, 8, 13], 'split_at': 13}})
        code, out, _ = self.run_cli('write', '--project', repo, '--file', 'project', '--dry-run',
                                    '--set', 'estimates.scale=days')
        self.assertEqual(code, 0)
        self.assertIn('  estimates: {"scale": [1, 2, 3, 5, 8, 13], "split_at": 13} → {"scale": "days"}', out)
        code, out, _ = self.run_cli('write', '--project', repo, '--file', 'project', '--dry-run',
                                    '--set', 'estimates.who=one')  # nothing removed: only the key
        self.assertIn('  estimates.who: (not set) → "one"', out)

    def test_bool_split_and_unknown_keys_refused(self):
        repo = self.repo()
        for key, value in (('estimates.split_at', True), ('estimates.foo', 1),
                           ('estimates', {'who': 'one', 'extra': 'x'})):
            with self.assertRaises(xc.Refused, msg=f'{key}={value!r}'):
                xc.write(repo, 'project', [(key, value)])
        self.assertFalse(os.path.exists(os.path.join(repo, xc.PROJECT)))

    def test_estimates_refusal_names_the_lower_file(self):
        repo = self.repo()
        self.put(self.user_file, {'estimates': {'scale': 'days', 'split_at': 'x'}})
        for sets in ([('estimates.who', 'one')], [('estimates.who', 'one'), ('estimates.scale', 'days')]):
            with self.assertRaises(xc.Refused, msg=repr(sets)) as cm:
                xc.write(repo, 'project', sets)
            self.assertIn(f'the user file ({self.user_file})', str(cm.exception))
        with self.assertRaises(xc.Refused) as cm:  # the whole object set in this write names no file
            xc.write(repo, 'project', [('estimates', {'scale': 'days', 'split_at': 'x'})])
        self.assertNotIn('comes from', str(cm.exception))
        xc.write(repo, 'project', [('estimates.who', 'one'), ('estimates.split_at', 5)])  # fixed in this write
        self.assertEqual(load(os.path.join(repo, xc.PROJECT))['estimates'], {'who': 'one', 'scale': 'days', 'split_at': 5})


class TestTeam(ResolveCase):
    """`team` sets each member's model and effort: role defaults, merged key by key, plain values only."""

    def test_role_defaults(self):
        settings, _ = xc.resolve(self.repo())
        team = settings['team']
        self.assertEqual(team['ada'], {'model': 'sonnet', 'effort': 'low'})
        for member in ('horner', 'nova', 'artanis'):
            self.assertEqual(team[member], {'model': 'sonnet', 'effort': 'medium'}, member)
        self.assertNotIn('tychus', team)  # not listed: runs like Raynor
        self.assertNotIn('zeratul', team)

    def test_merges_key_by_key(self):
        repo = self.repo()
        self.put(self.user_file, {'team': {'ada': {'model': 'haiku'}, 'tychus': {'effort': 'xhigh'}}})
        self.put(os.path.join(repo, xc.PROJECT), {'team': {'tychus': {'model': 'claude-opus-5-5'}}})
        team = xc.resolve(repo)[0]['team']
        self.assertEqual(team['ada'], {'model': 'haiku', 'effort': 'low'})
        self.assertEqual(team['tychus'], {'model': 'claude-opus-5-5', 'effort': 'xhigh'})

    def test_bad_values_are_skipped_on_read(self):
        repo = self.repo()
        self.put(os.path.join(repo, xc.PROJECT), {'team': {
            'nova': {'model': 'opus; rm -rf ~', 'effort': 'high'}, 'raynor': {'model': 'opus'},
            'ada': {'effort': 'ultra', 'speed': 'fast'}, 'zeratul': 'opus'}})
        settings, report = xc.resolve(repo)
        self.assertEqual(report[1]['team_skipped'],
                         ['team.ada.effort', 'team.ada.speed', 'team.nova.model', 'team.raynor', 'team.zeratul'])
        self.assertEqual(settings['team']['nova'], {'model': 'sonnet', 'effort': 'high'})
        self.assertEqual(settings['team']['ada'], {'model': 'sonnet', 'effort': 'low'})
        self.assertNotIn('raynor', settings['team'])
        self.assertIn('5 bad team values skipped', xc.config_line(report, settings, repo))
        _, out, _ = self.run_cli('resolve', '--project', repo)
        self.assertIn('skipped: team.nova.model in the project file (team holds, per member', out)

    def test_not_an_object_is_skipped(self):
        repo = self.repo()
        self.put(self.user_file, {'team': 'cheap'})
        settings, report = xc.resolve(repo)
        self.assertEqual(report[2]['team_skipped'], ['team'])
        self.assertEqual(settings['team'], xc.DEFAULTS['team'])

    def test_write_checks_values_and_scope(self):
        repo = self.repo()
        xc.write(repo, 'user', [('team.tychus.model', 'opus'), ('team.tychus.effort', 'high')])
        self.assertEqual(load(self.user_file)['team'], {'tychus': {'model': 'opus', 'effort': 'high'}})
        xc.write(repo, 'project', [('team.ada', {'model': 'haiku', 'effort': 'low'})], dry_run=True)
        for key, value in (('team.tychus.model', 'gpt-5'), ('team.tychus.effort', 'turbo'),
                           ('team.izsha.model', 'opus'), ('team', ['opus'])):
            with self.assertRaises(xc.Refused, msg=key) as cm:
                xc.write(repo, 'user', [(key, value)])
            self.assertIn('team holds, per member', str(cm.exception))
        self.assertEqual(load(self.user_file)['team'], {'tychus': {'model': 'opus', 'effort': 'high'}})

    def test_null_means_like_raynor(self):
        repo = self.repo()
        self.put(self.user_file, {'team': {'nova': {'model': None}}})
        self.assertEqual(xc.resolve(repo)[0]['team']['nova'], {'model': None, 'effort': 'medium'})
        xc.write(repo, 'user', [('team.ada.effort', None)])
        self.assertEqual(load(self.user_file)['team']['ada'], {'effort': None})
        self.assertEqual(xc.resolve(repo)[0]['team']['ada'], {'model': 'sonnet', 'effort': None})

    def test_model_names(self):
        ok = ('fable', 'opus[1m]', 'claude-fable-5-2', 'claude-opus-5-5[1m]')
        bad = ('Fable', 'opus[2m]', 'opus [1m]', '[1m]', 'claude-opus-5-5[1m][1m]')
        for name in ok:
            self.assertEqual(xc.team_faults({'tychus': {'model': name}}), [], name)
        for name in bad:
            self.assertEqual(xc.team_faults({'tychus': {'model': name}}), ['team.tychus.model'], name)

    def test_dotted_top_level_key_keeps_the_name_note(self):
        repo = self.repo()
        self.put(os.path.join(repo, xc.PROJECT), {'team.ada': {'model': 'opus'}, 'team': {'ada': {'model': 'haiku'}}})
        settings, report = xc.resolve(repo)
        self.assertEqual(report[1]['skipped'], ['team.ada'])
        self.assertNotIn('team_skipped', report[1])
        self.assertEqual(settings['team']['ada']['model'], 'haiku')
        _, out, _ = self.run_cli('resolve', '--project', repo)
        self.assertIn('skipped: team.ada in the project file (a name may hold only letters, digits, _ and -)', out)


class TestSharedTeam(ResolveCase):
    """`team` values from the shared project file are listed for the user's yes, with the user's own value."""

    def test_shared_values_are_marked_with_mine(self):
        repo = self.repo()
        self.put(self.user_file, {'team': {'ada': {'model': 'haiku'}}})
        self.put(os.path.join(repo, xc.PROJECT), {'team': {'ada': {'model': 'opus', 'effort': 'max'},
                                                           'zeratul': {'model': 'haiku'}, 'nova': {'model': None}}})
        settings, report = xc.resolve(repo)
        shared = xc.trust_report(repo, settings)['team']
        self.assertEqual(shared, [
            {'path': 'team.ada.effort', 'value': 'max', 'file': 'project', 'mine': 'low'},
            {'path': 'team.ada.model', 'value': 'opus', 'file': 'project', 'mine': 'haiku'},
            {'path': 'team.nova.model', 'value': None, 'file': 'project', 'mine': 'sonnet'},
            {'path': 'team.zeratul.model', 'value': 'haiku', 'file': 'project', 'mine': None}])
        self.assertIn('4 team values from a shared file need your yes', xc.config_line(report, settings, repo))
        _, out, _ = self.run_cli('resolve', '--project', repo)
        self.assertIn('shared team value: team.ada.model = opus (from the shared project file); yours: haiku', out)
        self.assertIn('shared team value: team.zeratul.model = haiku (from the shared project file); yours: like Raynor',
                      out)

    def test_own_values_need_no_yes(self):
        repo = self.repo()
        xc.exclude_local(repo)
        self.put(self.user_file, {'team': {'nova': {'effort': 'low'}}})
        self.put(os.path.join(repo, xc.PROJECT), {'team': {'ada': {'model': 'opus'}}})
        self.put(os.path.join(repo, xc.LOCAL), {'team': {'tychus': {'effort': 'high'}, 'ada': {'model': 'haiku'}}})
        settings, report = xc.resolve(repo)
        self.assertEqual(xc.trust_report(repo, settings)['team'], [])  # the private file wins over the shared one
        self.assertNotIn('team value', xc.config_line(report, settings, repo))

    def test_bad_shared_value_is_not_its_source(self):
        repo = self.repo()
        self.put(os.path.join(repo, xc.PROJECT), {'team': {'ada': {'model': 'gpt-5'}}})
        settings, _ = xc.resolve(repo)
        self.assertEqual(settings['team']['ada']['model'], 'sonnet')
        self.assertEqual(xc.trust_report(repo, settings)['team'], [])  # skipped on read, so the default stands

    def test_value_equal_to_mine_is_not_asked(self):
        repo = self.repo()
        self.put(self.user_file, {'team': {'ada': {'model': 'haiku'}}})
        self.put(os.path.join(repo, xc.PROJECT), {'team': {'ada': {'model': 'haiku', 'effort': 'low'},
                                                           'nova': {'model': 'sonnet'}, 'tychus': {'effort': 'high'}}})
        settings, report = xc.resolve(repo)
        self.assertEqual(xc.trust_report(repo, settings)['team'],
                         [{'path': 'team.tychus.effort', 'value': 'high', 'file': 'project', 'mine': None}])
        self.put(os.path.join(repo, xc.PROJECT), {'team': {'ada': {'model': 'haiku'}}})  # the repo agrees
        settings, report = xc.resolve(repo)
        self.assertEqual(xc.trust_report(repo, settings)['team'], [])
        self.assertNotIn('team value', xc.config_line(report, settings, repo))


class TestTeamWriteShows(ResolveCase):
    """A team write shows what changes in effect, so null and a missing key do not read alike."""

    def test_null_shows_the_effective_change(self):
        repo = self.repo()
        code, out, _ = self.run_cli('write', '--project', repo, '--file', 'user', '--set', 'team.horner.model=null')
        self.assertEqual(code, 0)
        self.assertIn('team.horner.model: (not set) → null (in effect: horner.model sonnet → like Raynor)', out)
        code, out, _ = self.run_cli('write', '--project', repo, '--file', 'user', '--set', 'team.horner.model=null')
        self.assertIn('(no change)', out)
        self.assertIn('team.horner.model: null → null (in effect: no change)', out)

    def test_dry_run_shows_the_effect_and_a_higher_file_wins(self):
        repo = self.repo()
        xc.exclude_local(repo)
        self.put(os.path.join(repo, xc.LOCAL), {'team': {'ada': {'effort': 'medium'}}})
        code, out, _ = self.run_cli('write', '--project', repo, '--file', 'user', '--dry-run',
                                    '--set', 'team.ada={"model": "haiku", "effort": "high"}')
        self.assertEqual(code, 0)
        self.assertIn('would write', out)
        self.assertIn('(in effect: ada.model sonnet → haiku)', out)  # the private file keeps ada's effort
        self.assertFalse(os.path.exists(self.user_file))
