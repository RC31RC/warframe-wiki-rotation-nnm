import unittest
from collect import parse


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
        for key in ['tenet', 'coda', 'descendia', 'acrithis']:
            with self.assertRaises(ValueError):
                parse(key, b'<html><p>Just a moment...</p></html>')
