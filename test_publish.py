import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from publish import UTC, merge, observation, PAGES


class TestPublish(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 16, tzinfo=UTC)
        self.raw = dict(schema=1, replay=False, kind='tenet', fetchedAt=self.now.isoformat(),
                        source='https://wiki.warframe.com/w/' + PAGES['tenet'],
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
