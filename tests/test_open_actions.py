"""Tests for the Open Actions builder: the "Xel" rule (the page calls the members "Xel", and
copied text that says "Xel" stops the build), the label each item type shows, and the template's own wiring."""
import json
import os
import re
import subprocess

from helpers import PLUGIN, TempCase

OPEN_ACTIONS = os.path.join(PLUGIN, 'skills', 'ada', 'open-actions')
BUILD = os.path.join(OPEN_ACTIONS, 'build.py')
SAMPLE = os.path.join(OPEN_ACTIONS, 'sample-data.json')


class TestXelInOpenActions(TempCase):
    """"Xel" is the label the user reads, and a team name in copied text."""

    def build(self, data):
        """Write `data` to a temp file, run the builder, and return (result, output path)."""
        src, out = os.path.join(self.tmp, 'data.json'), os.path.join(self.tmp, 'page.html')
        self.put(src, data)
        r = subprocess.run(['python3', '-I', BUILD, '--data', src, '--out', out], capture_output=True, text=True)
        return r, out

    def sample(self):
        """Return the sample page data."""
        with open(SAMPLE, encoding='utf-8') as f:
            return json.load(f)

    def outside_ask(self, data):
        """Return the first open Ask or Check for a person outside Xel (one with an @mention)."""
        return next(a for a in data['actions'] if a['status'] == 'open' and a['type'] in ('ask', 'check')
                    and data['people'][a['who']].get('at'))

    def test_page_calls_the_members_xel(self):
        r, out = self.build(self.sample())
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        with open(out, encoding='utf-8') as f:
            page = f.read()
        self.assertRegex(page, r"'team'\?'Xel'")
        self.assertNotIn("The team follows up", page)

    def test_every_fixed_id_the_script_reads_is_on_the_page(self):
        with open(os.path.join(OPEN_ACTIONS, 'template.html'), encoding='utf-8') as f:
            page = f.read()
        ids = set(re.findall(r"\bel\('([\w-]+)'\)", page))
        self.assertTrue(ids)
        for name in ids:
            self.assertIn(f'id="{name}"', page)

    def test_every_type_has_a_visible_label(self):
        r, out = self.build(self.sample())
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        with open(out, encoding='utf-8') as f:
            page = f.read()
        kinds = page.split('var KINDS={', 1)[1].split('};', 1)[0]
        with open(BUILD, encoding='utf-8') as f:
            types = re.findall(r"'(\w+)'", re.search(r'^TYPES = \{(.*)\}$', f.read(), re.M).group(1))
        self.assertTrue(types)
        for key in types:
            self.assertRegex(kinds, rf"\b{key}:\['[^']+','<")

    def test_copied_text_with_xel_stops_the_build(self):
        data = self.sample()
        self.outside_ask(data)['text'] = 'Xel checked the limit; can the SMS account send 2,000 texts at 07:00?'
        r, out = self.build(data)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('"Xel"', r.stdout + r.stderr)
        self.assertFalse(os.path.exists(out))

    def test_topic_with_xel_stops_the_build(self):
        data = self.sample()
        data['topic'] = 'what Xel found about held texts'
        r, out = self.build(data)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(out))
