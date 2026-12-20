"""Tests for the Open Actions builder's "Xel" rule: the label reads "Xel follows up",
and copied text that says "Xel" stops the build."""
import json
import os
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

    def test_sample_says_xel_follows_up(self):
        r, out = self.build(self.sample())
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        with open(out, encoding='utf-8') as f:
            page = f.read()
        self.assertIn("Xel follows up", page)
        self.assertNotIn("The team follows up", page)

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
