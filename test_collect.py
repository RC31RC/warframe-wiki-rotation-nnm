import unittest
from unittest.mock import patch

from collect import CHALLENGE, main, parse
from sources import PAGES


def card(item, label, cost='40', currency='Hydraulystic_Fluid'):
    return (f'<div class="offeringsBox"><div><a href="/w/{currency}"><img></a>'
            f'<a href="/w/{currency}"><span>{cost}</span></a></div>'
            f'<div><a href="/w/{item}"><img></a></div>'
            f'<div><a href="/index.php?title={item}&amp;redlink=1">{label}</a></div></div>')


def shop(extra=''):
    current = (card('3_Day_Affinity_Booster', '3 Day Affinity Booster', '250', 'Hive-Drowned_Core')
               + card('Vosfor_Cache', '5 X Vosfor Cache', '90', 'Lastbloom_Signet')
               + card('Kuva', '5 X 20,000 Kuva') + extra)
    return ('<div><dl><dt>Weekly Rotation - Updated December, 21st</dt></dl>'
            f'<span class="loopTime">7D</span>{current}</div>').encode()


class TestCollector(unittest.TestCase):
    def test_offers(self):
        line = b'<div><p>Currently reported (as of January 1, 2026): A, B, C, 10,000 Kuva, Forma</p></div>'
        self.assertEqual(parse('acrithis', line)['offers'][3], {'name': 'Kuva', 'count': 10000})
        with self.assertRaises(ValueError):
            parse('acrithis', line.replace(b', Forma', b''))

    def test_floors(self):
        rows = ''.join(f'<tr><td>{i}</td><td>50x Vosfor</td><td>?</td></tr>' for i in range(1, 22))
        body = f'<table><tr><th>#</th><th>Normal Reward</th><th>Steel Path Reward</th></tr>{rows}</table>'
        floors = parse('descendia', body.encode())['floors']
        self.assertEqual(len(floors), 21)
        self.assertEqual(floors[0]['normal']['count'], 50)
        self.assertIsNone(floors[0]['steelPath'])

    def test_weapons(self):
        for key, suffix, count in [('tenet', '', 5), ('coda', ' (Batch B)', 7)]:
            rows = ''.join(f'<tr><td>Weapon {i}</td><td>Heat</td><td>29.3%</td></tr>' for i in range(count))
            body = f'<table><tr><th>Weapon{suffix}</th><th>Element</th><th>Bonus&nbsp;%</th></tr>{rows}</table>'.encode()
            self.assertEqual(len(parse(key, body)['weapons']), count)
            for invalid in (body + body, body.replace(b'29.3%', b'95%'), body.replace(b'Weapon 1', b'Weapon 0')):
                with self.assertRaises(ValueError):
                    parse(key, invalid)

    def test_challenge(self):
        for key in PAGES:
            with self.assertRaises(ValueError):
                parse(key, b'<html><p>Just a moment...</p></html>')

    def test_natahgasa_current_wares_only(self):
        data = parse('natahgasa', shop(card('Veiled_Riven_Cipher', 'Veiled Riven Cipher', '10,000', 'Chips')))
        self.assertEqual(data['dateLabel'], 'December, 21st')
        booster, cache, kuva, cipher = data['offers']
        self.assertEqual((booster['name'], booster['count']), ('3 Day Affinity Booster', 1))
        self.assertEqual((cache['name'], cache['multiplier'], cache['count']), ('Vosfor Cache', 5, 1))
        self.assertEqual(kuva, dict(name='Kuva', count=20000, multiplier=5,
                                    costs=[dict(name='Hydraulystic Fluid', count=40)]))
        self.assertEqual(cipher['costs'], [dict(name='Chips', count=10000)])

    def test_natahgasa_boundaries(self):
        nine = shop(''.join(card(f'Item_{i}', f'Item {i}') for i in range(6)))
        self.assertEqual(len(parse('natahgasa', nine)['offers']), 9)
        body = shop()
        for invalid in (body + body, body.replace(b'>7D<', b'>1D<'),
                        body.replace(b'>40<', b'>0<'), body.replace(b'>250<', b'>2,50<'),
                        body.replace(b'/w/Hydraulystic_Fluid', b'/w/Chips', 1),
                        body.replace(b'20,000 Kuva', b'20,000 Forma'),
                        body.replace(b'Kuva', b'NotKuva'),
                        shop(card('Kuva', 'Kuva')), shop(card('Bad', 'Bad', '?')),
                        shop(''.join(card(f'Item_{i}', f'Item {i}') for i in range(7)))):
            with self.assertRaises(ValueError):
                parse('natahgasa', invalid)

    def test_natahgasa_all_costs(self):
        source = shop().replace(b'>40</span></a>', b'>40</span></a><a href="/w/Chips"><img></a><a href="/w/Chips">200</a>')
        primary = parse('natahgasa', source)
        self.assertEqual(primary['offers'][-1]['costs'], [dict(name='Hydraulystic Fluid', count=40),
                                                         dict(name='Chips', count=200)])
        with self.assertRaises(ValueError):
            parse('natahgasa', source.replace(b'>200</a>', b'>0</a>'))

    def test_current_historical_and_unknown_names(self):
        body = shop(card('Violet_Archon_Shard', 'Violet Archon Shard', '200', 'Hive-Drowned_Core')
                    + card('Tauforged_Azure_Archon_Shard', 'Tauforged Azure Archon Shard')
                    + card('Riven_Splicer', 'Riven Splicer', '90', 'Sentient_Vitalizer')
                    + card('New_Item', 'New Item', '25', 'New_Cost'))
        offers = parse('natahgasa', body)['offers']
        self.assertEqual([o['name'] for o in offers[3:]], ['Violet Archon Shard',
                         'Tauforged Azure Archon Shard', 'Riven Splicer', 'New Item'])
        self.assertEqual(offers[6]['costs'], [dict(name='New Cost', count=25)])
        for offer in offers:
            self.assertEqual(set(offer), {'name', 'count', 'multiplier', 'costs'})
            self.assertTrue(all(set(cost) == {'name', 'count'} for cost in offer['costs']))

    def run_collection(self, arguments, responses):
        with (patch('sys.argv', ['collect.py', '--browser', __file__, *arguments]), patch('collect.Chromium'),
              patch('collect.ChromiumOptions'), patch('collect.time.sleep'), patch('collect.print'),
              patch('collect.write') as write, patch('collect.read_article', side_effect=responses) as read):
            result = main()
        urls = [call.args[1] for call in read.call_args_list]
        files = {call.args[0].stem: call.args[1] for call in write.call_args_list}
        return result, urls, files

    def test_challenge_stops_remaining_pages(self):
        result, urls, files = self.run_collection([], [CHALLENGE])
        self.assertEqual(result, 1)
        self.assertEqual(urls, [PAGES['acrithis']])
        self.assertEqual(files['status']['descendia'], 'not attempted')
        self.assertNotIn('natahgasa', files)

    def test_only_english_in_default_and_partial_collection(self):
        _, urls, files = self.run_collection([], [b'<div>bad</div>'] * 4 + [shop()])
        self.assertEqual(urls, list(PAGES.values()))
        self.assertEqual(len(urls), 5)
        self.assertTrue(all(url.startswith('https://wiki.warframe.com/w/') for url in urls))
        self.assertEqual(set(files['status']), set(PAGES))
        _, urls, _ = self.run_collection(['--pages', 'coda'], [CHALLENGE])
        self.assertEqual(urls, [PAGES['coda']])
        result, urls, files = self.run_collection(['--pages', 'natahgasa'], [shop()])
        self.assertEqual((result, urls), (0, [PAGES['natahgasa']]))
        self.assertEqual(set(files), {'status', 'natahgasa'})
        self.assertEqual(files['status'], {'natahgasa': 'ok'})
