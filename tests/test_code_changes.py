"""Tests for the Code Changes generator (render) and the reader comments on its page.

The sample in fixtures/code-changes is two versions of one made-up page: the second changes one code
block, removes card c4, and adds card c5 in the middle. TST-CMT codes name the ticket's test cases. The browser check runs the rendered pages in a
local headless Chrome, offline, with a stand-in for Claude; without Chrome it is skipped.
"""
import functools
import hashlib
import html
import http.server
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unittest

from helpers import FIXTURES, PLUGIN, TempCase

CODE_CHANGES = os.path.join(PLUGIN, 'skills', 'zeratul', 'code-changes')
CC = os.path.join(CODE_CHANGES, 'cc.py')
TEMPLATE = os.path.join(CODE_CHANGES, 'template.html')
OPEN_ACTIONS = os.path.join(PLUGIN, 'skills', 'ada', 'open-actions', 'template.html')
SAMPLE = os.path.join(FIXTURES, 'code-changes')


def read(path):
    """Return a UTF-8 file as text."""
    with open(path, encoding='utf-8') as f:
        return f.read()


class RenderCase(TempCase):
    """A test case with its own copy of the two sample versions, l1 and l2."""

    def setUp(self):
        """Copy the sample into the temp folder."""
        super().setUp()
        self.work = os.path.join(self.tmp, 'cc')
        shutil.copytree(SAMPLE, self.work)

    def path(self, *parts):
        """Return a path inside the sample copy."""
        return os.path.join(self.work, *parts)

    def edit(self, name, old, new):
        """Replace text that occurs exactly once in a sample file."""
        text = read(self.path(name))
        self.assertEqual(text.count(old), 1, f'{old!r} in {name}')
        self.put(self.path(name), text.replace(old, new))

    def note(self, version, key, **fields):
        """Change fields of one note."""
        notes = json.loads(read(self.path(version, 'notes.json')))
        notes[key].update(fields)
        self.put(self.path(version, 'notes.json'), notes)

    def render(self, version='l1', previous=None):
        """Run cc.py render on a version; return (result, output path)."""
        out = self.path(version, 'page.html')
        args = [x for n in ('chunks', 'notes', 'page') for x in (f'--{n}', self.path(version, f'{n}.json'))]
        if previous:
            args += ['--previous', self.path(version, 'chunks-prev.json')]
        r = subprocess.run(['python3', '-I', CC, 'render', *args, '--content', self.path(version, 'content.html'), '--out', out],
                           capture_output=True, text=True)
        return r, out

    def page(self, version='l1', previous=None):
        """Render a version that must succeed; return (page text, printed output)."""
        r, out = self.render(version, previous)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        return read(out), r.stdout

    def stops(self, *expected, version='l1', previous=None):
        """Render a version that must stop, naming every expected text, and write nothing."""
        r, out = self.render(version, previous)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        for text in expected:
            self.assertIn(text, r.stderr)
        self.assertNotIn('Traceback', r.stderr)
        self.assertFalse(os.path.exists(out))
        self.assertFalse(os.path.exists(self.path(version, 'cards.json')))


class TestPage(RenderCase):
    """The page as render writes it."""

    def test_both_versions_render(self):
        self.page('l1')
        _, said = self.page('l2', previous=True)
        self.assertNotIn('warn', said)

    def test_the_sample_versions_belong_together(self):
        self.page('l1')
        self.assertEqual(read(self.path('l1', 'chunks.json')), read(self.path('l2', 'chunks-prev.json')))
        self.assertEqual(json.loads(read(self.path('l1', 'cards.json'))), json.loads(read(self.path('l2', 'cards-prev.json'))))

    def test_every_card_and_block_can_take_a_comment(self):
        """TST-CMT-001."""
        page, _ = self.page('l1')
        body = page.split('<div class="wrap">', 1)[1].split('<footer', 1)[0]
        for card in re.findall(r'<article class="change"(.*?)</article>', body, re.S):
            self.assertRegex(card, r'^ id="c\d+"')
            self.assertIn('class="ch-body"', card)
        blocks = re.findall(r'<div class="cw-row" id="k-([^"]+)">', body)
        keys = [c['key'] for c in json.loads(read(self.path('l1', 'chunks.json')))['chunks']]
        self.assertEqual(sorted(blocks), sorted(keys))
        self.assertEqual(body.count('class="cw-note"'), len(keys))
        for key in keys:  # the page keeps a comment only under an id of this form
            self.assertRegex(key, r'^[0-9a-f]{10}(-\d{1,4})?$')

    def test_shown_placeholders_and_script_text_stay_as_written(self):
        page, _ = self.page('l1')
        self.assertIn('Built from {{VERSION}}&lt;/p&gt;', page)
        self.assertIn('&lt;script&gt;window.preview = {{DATA}};&lt;/script&gt;', page)
        self.assertIn('id="stamp">v1.0-20261118-0915<', page)
        self.assertEqual(re.findall(r'\{\{\w+\}\}', page), ['{{VERSION}}', '{{DATA}}'])

    def test_any_shown_code_stays_as_written(self):
        """TST-CMT-020."""
        shown = ['<script>alert(1)</script>', '</script>', '<img onerror=x>', 'javascript:x', '{{CONTENT}}', '{{TITLE}}', '{{BUILT}}',
                 '<!--CODE-SECTION-->', '<!--', '<form>', '<meta http-equiv="refresh">',
                 '<style>', '</style>', '<title>', '<textarea>', '<xmp>', '<noscript>', '<noembed>', '<noframes>', '<plaintext>', '<![CDATA[']
        data = json.loads(read(self.path('l1', 'chunks.json')))
        chunk = next(c for c in data['chunks'] if c['key'] == 'c4b8f16b05')
        first = next(r for r in chunk['rows'] if r[0] == ' ')
        chunk['rows'] += [[' ', first[1] + 50 + i, first[2] + 50 + i, line] for i, line in enumerate(shown)]
        chunk['file'] = '{{DATA}}<script>.html'
        self.put(self.path('l1', 'chunks.json'), data)
        page, _ = self.page('l1')
        lines = [html.unescape(x) for x in re.findall(r'<td class="tx">(.*?)</td>', page)]
        self.assertLess(set(shown), set(lines))
        self.assertIn('{{DATA}}&lt;script&gt;.html', page)
        self.assertEqual(page.count('<section id="code">'), 1)

    def test_ticket_key_cannot_break_out_of_the_data_block(self):
        key = 'A"\'</script><b>\\'
        data = json.loads(read(self.path('l1', 'page.json')))
        self.put(self.path('l1', 'page.json'), {**data, 'key': key})
        page, _ = self.page('l1')
        block = page.split('id="cc-data">', 1)[1].split('</script>', 1)[0]
        self.assertEqual(json.loads(block), {'key': key})

    def test_every_fixed_id_the_script_reads_is_on_the_page(self):
        page = read(TEMPLATE)
        ids = set(re.findall(r"\$\('([\w-]+)'\)", page))
        self.assertTrue(ids)
        for name in ids:
            self.assertIn(f'id="{name}"', page)

    def test_comments_are_only_ever_set_as_text(self):
        script = read(TEMPLATE).rsplit('<script>', 1)[1]
        self.assertNotRegex(script, r'innerHTML|outerHTML|insertAdjacentHTML|document\.write')

    def test_send_errors_match_open_actions(self):
        """TST-CMT-011."""
        def codes(path):
            text = read(path)
            return (set(re.findall(r"(?:code|state)===?'(\w+)'", text))
                    | set(re.findall(r'^    (\w+):\'Not sent', text, re.M))) - {'available'}
        ours, theirs = codes(TEMPLATE), codes(OPEN_ACTIONS)
        self.assertIn('consent_required', theirs)
        self.assertLessEqual(theirs, ours)
        self.assertLessEqual({'forbidden', 'claude_unavailable', 'thread_limit', 'reply_limit', 'invalid', 'not_granted',
                              'capability_disabled', 'capability_removed', 'writers_only'}, ours)
        self.assertIn("fallback('Not sent ('+(code||'error')", read(OPEN_ACTIONS))  # it answers every other code


class TestCardIds(RenderCase):
    """A card id never comes to mean another card: TST-CMT-014 (errors), 015 (record), 016 (added in the middle)."""

    def test_record_keeps_every_id_ever_used(self):
        self.page('l2', previous=True)
        cards = json.loads(read(self.path('l2', 'cards.json')))
        self.assertEqual(list(cards), ['c1', 'c2', 'c3', 'c4', 'c5'])
        self.assertEqual(cards['c4'], {'title': 'README names the setting', 'on_page': False})
        self.assertTrue(cards['c5']['on_page'])

    def test_missing_id(self):
        self.edit('l1/content.html', '<article class="change" id="c2">', '<article class="change">')
        self.stops('change card "Texts are held at night" has no id')

    def test_badly_formed_id(self):
        for bad in ('c02', 'change-2', 'c', 'c2b', 'C1', 'card1', 'c\u0662', 'c1\uff12'):
            with self.subTest(bad):
                shutil.copy(os.path.join(SAMPLE, 'l1', 'content.html'), self.path('l1'))
                self.edit('l1/content.html', 'id="c2"', f'id="{bad}"')
                self.stops(f'change card id "{bad}"')

    def test_repeated_id(self):
        self.edit('l1/content.html', 'id="c2"', 'id="c1"')
        self.stops('change card id c1 is used twice')

    def test_card_without_a_title(self):
        self.edit('l1/content.html', '<h3>Texts are held at night</h3>', '')
        self.stops('change card c2 has no <h3> title')

    def test_removed_id_for_a_different_card(self):
        self.edit('l2/content.html', 'id="c5"', 'id="c4"')
        self.put(self.path('l2', 'cards-prev.json'),
                 {**json.loads(read(self.path('l2', 'cards-prev.json'))), 'c4': {'title': 'README names the setting', 'on_page': False}})
        self.stops('c4 belonged to the removed card "README names the setting"', version='l2', previous=True)

    def test_id_of_a_card_removed_in_this_version_for_a_different_card(self):
        """An id goes from one card to another in one step: the title says so, so render warns."""
        self.edit('l2/content.html', 'id="c5"', 'id="c4"')
        _, said = self.page('l2', previous=True)
        self.assertIn('warn: c4: the card title changed from "README names the setting"', said)

    def test_removed_card_comes_back_under_its_old_id(self):
        prev = json.loads(read(self.path('l2', 'cards-prev.json')))
        prev['c3']['on_page'] = False
        self.put(self.path('l2', 'cards-prev.json'), prev)
        self.page('l2', previous=True)

    def test_renumbered_cards(self):
        """A new card in the middle must not push the ids below it."""
        self.edit('l2/content.html', 'id="c3"', 'id="c4"')
        self.edit('l2/content.html', 'id="c5"', 'id="c3"')
        self.stops('"The preview shows its version" was c3 and is now c4', version='l2', previous=True)

    def test_swapped_cards(self):
        self.edit('l2/content.html', 'id="c1"', 'id="c9"')
        self.edit('l2/content.html', 'id="c2"', 'id="c1"')
        self.edit('l2/content.html', 'id="c9"', 'id="c2"')
        self.stops('was c2 and is now c1', 'was c1 and is now c2', version='l2', previous=True)

    def test_two_cards_may_share_a_title(self):
        self.edit('l2/content.html', '<h3>Held texts go out in the morning</h3>', '<h3>Texts are held at night</h3>')
        _, said = self.page('l2', previous=True)
        self.assertNotIn('warn', said)

    def test_changed_title_warns(self):
        self.edit('l2/content.html', '<h3>Texts are held at night</h3>', '<h3>Texts wait at night</h3>')
        _, said = self.page('l2', previous=True)
        self.assertIn('warn: c2: the card title changed from "Texts are held at night" to "Texts wait at night"', said)

    def test_no_record_to_compare_with_is_said(self):
        self.assertIn('warn: card ids not compared', self.page('l1')[1])  # the first render of a page
        os.remove(self.path('l2', 'cards-prev.json'))
        self.assertIn('warn: card ids not compared', self.page('l2', previous=True)[1])
        self.page('l1')
        shutil.copy(self.path('l1', 'cards.json'), self.path('l2', 'cards-prev.json'))
        self.assertIn('pass --previous', self.page('l2')[1])


class TestActiveHtml(RenderCase):
    """The page can post as the reader, so nothing in its content may run."""

    KEY = 'bac502e53d'

    def test_each_kind_stops_and_names_the_block(self):
        """TST-CMT-021."""
        kinds = {
            '<form action="a">': '<form>', '<FORM><button formaction="javascript:x()">hi</button></FORM>': '<form>',
            '<meta http-equiv="refresh" content="0;url=a">': '<meta>', '<meta name="a">': '<meta>',
            '<svg><a xlink:href="JaVaScRiPt:x()">hi</a></svg>': 'xlink:href=', '<script src="a"/>': '<script>',
            '<script>x()</script>': '<script>', '<IFRAME src="a.html"></IFRAME>': '<iframe>', '<frame src="a">': '<frame>',
            '<object data="a"></object>': '<object>', '<embed src="a">': '<embed>', '<base href="https://example.com/">': '<base>',
            '<img src="x" onerror="x()">': 'onerror=', '<svg/onload=x()></svg>': 'onload=', '<b ONCLICK=x()>hi</b>': 'onclick=',
            '<a href="javascript:x()">hi</a>': 'javascript:', '<a href=" JAVA&#10;SCRIPT&colon;x()">hi</a>': 'javascript:',
            '<svg><a><set attributeName="href" to="javascript:x()"/></a></svg>': 'to=',
            '<svg><style><img src="x" onerror="x()"></style></svg>': '<style>',
            '<svg><title>Clock</title></svg>': '<title>', '<plaintext>': '<plaintext>',
            '<a title="<b>">hi</a>': 'an unescaped < inside <a>', '<a title="a"<b>hi</a>': 'an unescaped < inside <a>',
            '<![CDATA[<a title="><img src=x onerror=x()>">]]>': 'an unescaped < inside <a>',
            '<!--> <img src="x" onerror="x()"> -->': 'onerror=', '<![CDATA[ > <img src="x" onerror="x()"> ]]>': 'onerror=',
        }
        # a browser ends the tag at the first closing tag, so the image is real; a parser sees only a title text
        for tag in ('noscript', 'style', 'title', 'textarea', 'xmp', 'noembed', 'noframes'):
            kinds[f'<{tag}><p title="</{tag}><img src=x onerror=x()>">t</p></{tag}>'] = f'<{tag}>'
        for markup, name in kinds.items():
            with self.subTest(markup):
                self.note('l1', self.KEY, why=markup)
                self.stops('active HTML is not allowed', name, f'block k-{self.KEY}')

    def test_every_raw_field_is_checked(self):
        """TST-CMT-021."""
        bad = '<img src="x" onerror="x()">'
        entry = {'call': 'is_quiet_time(a, b)', 'returns': 'True', 'note': bad}
        used = {'in': 'a()', 'where': 'a.py:1', 'note': bad}
        for fields in ({'title': bad}, {'does': [bad]}, {'examples': [entry]}, {'used_by': [used]},
                       {'examples': [], 'no_example': bad}, {'used_by': [], 'no_usages': bad}):
            with self.subTest(fields):
                shutil.copy(os.path.join(SAMPLE, 'l1', 'notes.json'), self.path('l1'))
                self.note('l1', self.KEY, **fields)
                self.stops('onerror=')

    def test_a_section_and_a_card_are_named(self):
        self.edit('l1/content.html', 'One line for the people', '<i onclick="x()">One</i> line for the people')
        self.edit('l1/content.html', 'The rule uses', '<i onclick="x()">The</i> rule uses')
        self.stops('onclick= on <i> in card c4', 'onclick= on <i> in section tips')

    def test_a_tag_that_never_ends(self):
        self.put(self.path('l1', 'content.html'), read(self.path('l1', 'content.html')) + '<img src=x onerror=x() ')
        self.stops('never ends')

    def test_text_about_active_html_is_fine(self):
        """TST-CMT-021, the harmless cases."""
        self.note('l1', self.KEY, why='Stops on <code>&lt;script&gt;</code>, <code>&lt;style&gt;</code>, <code>onclick=</code> and <code>javascript:</code>.',
                  examples=[{'call': 'is_quiet_time("<script>", "javascript:x()")', 'returns': '<img onerror=x()>'}])
        data = json.loads(read(self.path('l1', 'page.json')))
        data['requirements'][0]['text'] = 'No <script>, no onclick="x()", no javascript: address.'
        self.put(self.path('l1', 'page.json'), data)
        self.page('l1')


def find_chrome():
    """Return a local Chrome or Chromium, or None."""
    mac = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    names = ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome')
    return next(filter(None, map(shutil.which, names)), mac if os.path.exists(mac) else None)


class Site(http.server.SimpleHTTPRequestHandler):
    """Serve the rendered pages on this machine, and take the result the check posts back."""

    def do_POST(self):
        """Keep the posted result and wake the test."""
        self.server.result = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.send_response(204)
        self.end_headers()
        self.server.finished.set()

    def log_message(self, *args):
        """Keep the test output clean."""


@unittest.skipUnless(find_chrome(), 'no Chrome or Chromium on this machine: the comments were not run in a browser')
class TestInBrowser(RenderCase):
    """The comments in a real browser: fixtures/code-changes/browser-check.js has the steps."""

    TIMEOUT = 90

    def worst_case(self):
        """Make a version whose ticket key, page version and first card title are far too long."""
        shutil.copytree(self.path('l1'), self.path('worst'))
        data = json.loads(read(self.path('worst', 'page.json')))
        self.put(self.path('worst', 'page.json'), {**data, 'key': '\u4e2d' * 200, 'version': '\u4e2d' * 200})
        self.edit('worst/content.html', '<h3>Quiet hours in one place</h3>', f'<h3>{"\u4e2d" * 500}</h3>')

    def long_names(self):
        """Make a version with a changed prompt file and long unbroken names in every kind of text."""
        shutil.copytree(self.path('l1'), self.path('long'))
        name = 'hold_customer_texts_in_quiet_hours_until_the_store_opens_again'
        prompt = 'services/notify/app/prompts/skills/explain_quiet_hours_to_customer.md'
        data, page = (json.loads(read(self.path('long', f'{n}.json'))) for n in ('chunks', 'page'))
        for chunk in data['chunks']:
            if chunk['file'] == 'README.md':
                chunk.update(file=prompt, path=prompt, old_path=prompt, kind='prompt')
            for scope in chunk['scope']:
                scope['name'] = name
        self.put(self.path('long', 'chunks.json'), data)
        page.update(prompt_summary=f'<p>{name}</p>', sets={'committed': name, 'uncommitted': name})
        page['requirements'][0].update(short=name, text=name)
        self.put(self.path('long', 'page.json'), page)
        self.note('long', 'bac502e53d', title=name, why=name, does=[name],
                  examples=[{'given': name, 'call': name, 'returns': name, 'src': 'reading', 'note': name}],
                  used_by=[{'in': name, 'where': prompt + ':15', 'impact': 'new', 'line': name}])
        for text in ('notify-service · feat', 'No Texts at Night', 'Customer texts wait', 'The Changes, One by One',
                     'Quiet hours in one place', 'One function answers', 'Time zones', 'The rule uses'):
            self.edit('long/content.html', text, name)
        self.edit('long/content.html', '<!--CODE-SECTION-->',
                  '<div class="tbl"><table><tr><th>Priority</th><th>What happens</th><th>Where</th></tr>'
                  '<tr><td id="word">emergency</td><td>The text goes out at once, also at night, and the store sees it in its log.</td>'
                  f'<td>{name}</td></tr></table></div>\n<!--CODE-SECTION-->')

    def merged(self):
        """Make a next version of l1: its first two blocks are one block, and card c2 went into card c1."""
        shutil.copytree(self.path('l1'), self.path('merged'))
        for name in ('chunks-prev.json', 'cards-prev.json'):
            shutil.copy(self.path('l2', name), self.path('merged'))
        data, notes = (json.loads(read(self.path('merged', f'{n}.json'))) for n in ('chunks', 'notes'))
        first, second = data['chunks'][:2]
        self.assertEqual((first['file'], first['hunk']), (second['file'], second['hunk']))
        rows = first['rows'] + second['rows']
        text = '\n'.join([first['file'], *(r[0] + r[3] for r in rows if r[0] != ' ')])  # as collect makes a key
        key = hashlib.sha1(text.encode()).hexdigest()[:10]
        data['chunks'][:2] = [{**second, 'key': key, 'rows': rows, 'adds': first['adds'] + second['adds'],
                               'scope': first['scope'] + second['scope']}]
        notes[key] = notes[second['key']]
        self.put(self.path('merged', 'chunks.json'), data)
        self.put(self.path('merged', 'notes.json'), notes)
        content = read(self.path('merged', 'content.html'))
        content = re.sub(r'<article class="change" id="c2">.*?</article>\n', '', content, flags=re.S)
        self.put(self.path('merged', 'content.html'), content)

    def planted(self):
        """Make a version whose note carries the id of the page's own data block."""
        shutil.copytree(self.path('l1'), self.path('planted'))
        self.note('planted', 'bac502e53d', why='<b id="cc-data">{"key": "OTHER-9"}</b>')

    def test_comments(self):
        site = self.folder('site')
        self.worst_case()
        self.long_names()
        self.merged()
        self.planted()
        for version in ('l1', 'l2', 'worst', 'long', 'merged', 'planted'):
            page, _ = self.page(version, previous=version in ('l2', 'merged'))
            self.put(os.path.join(site, f'{version}.html'), '<!DOCTYPE html><script>window.claude = parent.fakeClaude</script>' + page)
        shutil.copy(self.path('browser-check.js'), site)
        self.put(os.path.join(site, 'check.html'), '<!DOCTYPE html><meta charset="utf-8"><script src="browser-check.js"></script>')

        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Site, directory=site))
        server.result, server.finished = None, threading.Event()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        profile = tempfile.mkdtemp(prefix='xel-chrome-')
        self.addCleanup(shutil.rmtree, profile, True)
        log = open(os.path.join(self.tmp, 'chrome.log'), 'w+', encoding='utf-8')
        self.addCleanup(log.close)
        chrome = subprocess.Popen(
            [find_chrome(), '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
             '--disable-background-networking', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
             f'--user-data-dir={profile}', '--window-size=1280,900', f'http://127.0.0.1:{server.server_port}/check.html'],
            stdout=log, stderr=log)
        try:
            done = server.finished.wait(self.TIMEOUT)
        finally:
            chrome.terminate()
            chrome.wait(20)
        log.seek(0)
        self.assertTrue(done, f'the browser check did not finish in {self.TIMEOUT} s:\n{log.read()[-2000:]}')

        self.assertGreater(len(server.result), 30)
        for check in server.result:
            with self.subTest(check['name']):
                self.assertTrue(check['ok'], check['detail'])


if __name__ == '__main__':
    unittest.main()
