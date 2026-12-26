import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from publish import UTC, merge, observation
from sources import PAGES, ZH_PAGES, localize_natahgasa, read_names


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
        for invalid in (dict(raw, diagnosticOnly=True), dict(raw, source='https://warframe.huijiwiki.com/wiki/娜塔喀萨')):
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
            expected = observation('natahgasa', raw, self.now)
            self.assertEqual(current['reports'], [tenet, dict(expected, data=localize_natahgasa(raw['data']))])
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
            expected = observation('natahgasa', raw, later)
            self.assertEqual(updated['reports'], [tenet, dict(expected, data=localize_natahgasa(raw['data']))])

    def test_localization_keeps_original_observation_and_expiry(self):
        raw = self.natahgasa(self.now)
        old = observation('natahgasa', raw, self.now)
        old['data'] = raw['data']
        old['data']['offers'][0]['zhName'] = '旧名称'
        previous = {'schema': 1, 'reports': [old]}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            later = self.now + timedelta(hours=2)
            (root / 'status.json').write_text('{"natahgasa":"ok"}')
            (root / 'natahgasa.json').write_text(json.dumps(dict(raw, fetchedAt=later.isoformat())))
            updated = merge(previous, root, later)
            stored = updated['reports'][0]
            self.assertEqual(stored['observedAt'], old['observedAt'])
            self.assertEqual(stored['expiry'], old['expiry'])
            self.assertEqual(stored['data']['offers'][0]['zhName'], 'Umbra Forma')
            self.assertEqual(stored['data']['offers'][1]['costs'][0]['zhName'], '筹码')
            self.assertEqual(old['data']['offers'][0]['zhName'], '旧名称')
            self.assertEqual(merge(updated, root, later), updated)

    def new_week(self, root):
        raw = self.natahgasa(self.now)
        raw['data']['offers'][0].update(name='New Item', zhName='伪造名称', costs=[
            dict(name='New Cost', count=7), dict(name='Chips', count=10)])
        zh = dict(raw, diagnosticOnly=True, source=ZH_PAGES['natahgasa'], data={
            'names': {'offers': {'New Item': '新商品', 'Kuva': '错误', 'Unused': '未上架'},
                      'costs': {'New Cost': '新材料'}},
            'offers': [dict(name='Unused', count=99)]})
        (root / 'status.json').write_text('{"natahgasa":"ok","natahgasa.zh":"ok"}')
        (root / 'natahgasa.json').write_text(json.dumps(raw))
        (root / 'natahgasa.zh.json').write_text(json.dumps(zh))
        return raw, zh

    def test_new_names_persist_without_replacing_stock_or_extending_week(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw, zh = self.new_week(root)
            names = read_names()
            old = observation('natahgasa', raw, self.now)
            later = self.now + timedelta(minutes=3)
            raw['fetchedAt'] = later.isoformat()
            (root / 'natahgasa.json').write_text(json.dumps(raw))
            current = merge({'reports': [old]}, root, later, names=names, lookup=self.fail)
            stored, = current['reports']
            self.assertEqual(stored['observedAt'], self.now.isoformat())
            self.assertEqual(stored['expiry'], old['expiry'])
            item, cache, kuva = stored['data']['offers']
            self.assertEqual((item['zhName'], kuva['zhName']), ('新商品', '赤毒'))
            self.assertEqual(item['costs'], [dict(name='New Cost', zhName='新材料', count=7),
                                             dict(name='Chips', zhName='筹码', count=10)])
            self.assertNotIn('Unused', names['offers'])
            self.assertEqual(names['costs']['New Cost'], '新材料')
            (root / 'status.json').write_text('{"natahgasa":"ok","natahgasa.zh":"browser exit 47"}')
            self.assertEqual(merge(current, root, later, names=names, lookup=self.fail), current)

    def test_untrusted_chinese_data_does_not_poison_translations(self):
        with tempfile.TemporaryDirectory() as folder, patch('localization.print'):
            root = Path(folder)
            raw, zh = self.new_week(root)
            for change in [dict(replay=True), dict(diagnosticOnly=False), dict(source=PAGES['natahgasa']),
                           dict(kind='coda'), dict(fetchedAt=(self.now - timedelta(hours=1)).isoformat()),
                           dict(data={'names': None})]:
                (root / 'natahgasa.zh.json').write_text(json.dumps(dict(zh, **change)))
                merged = merge({'reports': []}, root, self.now, lookup=lambda keys: {'New Cost': '语言表名称'})
                item = merged['reports'][0]['data']['offers'][0]
                self.assertIsNone(item['zhName'])
                self.assertEqual(item['costs'][0]['zhName'], '语言表名称')
            (root / 'status.json').write_text('{"natahgasa":"ok","natahgasa.zh":"browser exit 47"}')
            def unavailable(keys):
                self.assertEqual(keys, {'New Cost', 'New Item'})
                raise OSError()
            merged = merge({'reports': []}, root, self.now, lookup=unavailable)
            item = merged['reports'][0]['data']['offers'][0]
            self.assertIsNone(item['zhName'])
            self.assertEqual(item['costs'][0], dict(name='New Cost', count=7, zhName=None))

    def test_chinese_only_cannot_publish_or_extend_names(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.new_week(root)
            names = read_names()
            (root / 'status.json').write_text('{"natahgasa":"browser exit 47","natahgasa.zh":"ok"}')
            self.assertEqual(merge({'reports': []}, root, self.now, names=names, lookup=self.fail)['reports'], [])
            self.assertEqual(names, read_names())

    def test_written_snapshot_is_valid_json(self):
        from publish import save
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'latest' / 'rotations.json'
            save(target, self.raw)
            self.assertEqual(json.loads(target.read_text()), self.raw)

    def test_reference_checksum_and_ambiguity(self):
        import gzip
        import hashlib
        from io import BytesIO
        from localization import language_names

        body = gzip.compress(json.dumps({
            '1': dict(text='ABC', zhText='甲'),
            '2': dict(text='abc', zhText='乙'),
            '3': dict(text='DEF', zhText='丙'),
            '4': dict(text='DEF', zhText='丙'),
            '5': dict(text='XYZ', zhText='丁')
        }).encode())
        with patch('localization.urlopen', return_value=BytesIO(body)):
            with self.assertRaises(ValueError):
                language_names({'abc', 'def'})
        with (patch('localization.urlopen', return_value=BytesIO(body)),
              patch('localization.LANGUAGE_SHA256', hashlib.sha256(body).hexdigest())):
            self.assertEqual(language_names({'abc', 'def'}), {'def': '丙'})
