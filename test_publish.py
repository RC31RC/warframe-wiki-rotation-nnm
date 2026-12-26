import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from publish import UTC, merge, observation
from sources import PAGES, ZH_PAGES


class TestPublish(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 16, tzinfo=UTC)
        self.raw = dict(schema=1, replay=False, kind='tenet', fetchedAt=self.now.isoformat(),
                        source=PAGES['tenet'],
                        data=dict(batch=None, weapons=[{'name': 'Tenet Ferrox'}]))

    def test_unchanged_and_failed_do_not_renew(self):
        snapshot = {'schema': 1, 'reports': [observation('tenet', self.raw, self.now)]}
        later = self.now + timedelta(days=4)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'status.json').write_text('{"tenet":"ok","coda":"not attempted"}')
            (root / 'tenet.json').write_text(json.dumps(dict(self.raw, fetchedAt=later.isoformat())))
            self.assertEqual(snapshot, merge(snapshot, root, later))

    def test_wrong_source_batch_week_or_replay(self):
        for raw in (dict(self.raw, source='wrong'), dict(self.raw, replay=True),
                    dict(self.raw, data=dict(batch='A', weapons=[{}])),
                    dict(self.raw, kind='descendia', source='https://wiki.warframe.com/w/The_Descendia',
                         data=dict(dateLabel='Week Of: 12/07/2026', floors=[{}]))):
            with self.assertRaises(ValueError):
                observation(raw['kind'], raw, self.now)

    def natahgasa(self, when):
        offers = [dict(name=name, count=1, multiplier=1, costs=[dict(name='Chips', count=30)])
                  for name in ('Umbra Forma', 'Vosfor Cache', 'Kuva')]
        return dict(self.raw, kind='natahgasa', source=PAGES['natahgasa'], fetchedAt=when.isoformat(),
                    data=dict(dateLabel=when.strftime('%B %d, %Y'), offers=offers))

    def test_natahgasa_utc_week(self):
        monday = datetime(2026, 12, 21, tzinfo=UTC)
        before = monday - timedelta(minutes=1)
        raw = self.natahgasa(before)
        self.assertEqual(observation('natahgasa', raw, before)['expiry'], monday.isoformat())
        with self.assertRaises(ValueError):
            observation('natahgasa', raw, monday)
        first = observation('natahgasa', self.natahgasa(monday), monday)
        self.assertEqual(first['expiry'], (monday + timedelta(days=7)).isoformat())
        self.assertEqual(first['data']['dateLabel'], 'December 21, 2026')

    def test_natahgasa_undated_year_and_diagnostic_rejection(self):
        now = datetime(2027, 1, 1, tzinfo=UTC)
        raw = self.natahgasa(now)
        raw['data']['dateLabel'] = 'December, 28th'
        self.assertEqual(observation('natahgasa', raw, now)['expiry'], '2027-01-04T00:00:00+00:00')
        for invalid in (dict(raw, diagnosticOnly=True), dict(raw, source=ZH_PAGES['natahgasa'])):
            with self.assertRaises(ValueError):
                observation('natahgasa', invalid, now)
        for label in ('December, 21st', 'December 28, 2025', 'January 2nd', 'unknown'):
            raw['data']['dateLabel'] = label
            with self.assertRaises(ValueError):
                observation('natahgasa', raw, now)

    def test_natahgasa_partial_publish_and_reordering(self):
        tenet = observation('tenet', self.raw, self.now)
        snapshot = {'schema': 1, 'reports': [tenet]}
        raw = self.natahgasa(self.now)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'status.json').write_text('{"natahgasa":"ok","tenet":"not attempted"}')
            path = root / 'natahgasa.json'
            path.write_text(json.dumps(raw))
            current = merge(snapshot, root, self.now)
            self.assertEqual(current['reports'], [tenet, observation('natahgasa', raw, self.now)])
            later = self.now + timedelta(hours=1)
            raw['fetchedAt'] = later.isoformat()
            raw['data']['offers'].reverse()
            path.write_text(json.dumps(raw))
            self.assertEqual(merge(current, root, later), current)
            raw['data']['offers'][0]['costs'][0]['count'] = 0
            path.write_text(json.dumps(raw))
            with patch('publish.print') as warn:
                self.assertEqual(merge(current, root, later), current)
                warn.assert_called_once()
            raw['data']['offers'][0]['costs'][0]['count'] = 50
            path.write_text(json.dumps(raw))
            updated = merge(current, root, later)
            self.assertEqual(updated['reports'], [tenet, observation('natahgasa', raw, later)])

    def test_chinese_only_status_does_not_promote_diagnostics_or_stale_files(self):
        original = {'schema': 1, 'reports': [observation('tenet', self.raw, self.now)]}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'status.json').write_text('{"natahgasa":"not attempted","natahgasa.zh":"ok"}')
            (root / 'natahgasa.json').write_text(json.dumps(self.natahgasa(self.now)))
            (root / 'natahgasa.zh.json').write_text(json.dumps(dict(self.natahgasa(self.now), diagnosticOnly=True)))
            self.assertEqual(merge(original, root, self.now), original)
