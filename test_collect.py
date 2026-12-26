import unittest
from unittest.mock import patch

from collect import CHALLENGE, main, parse
from diagnostics import comparison
from sources import PAGES, ZH_PAGES


def card(item, label, cost='40', currency='Hydraulystic_Fluid'):
    return (f'<div><div><a href="/wiki/{currency}"><img></a>'
            f'<a href="/wiki/{currency}"><span>{cost}</span></a></div>'
            f'<div><a href="/wiki/{item}"><img></a></div>'
            f'<div><a href="/index.php?title={item}&amp;redlink=1">{label}</a></div></div>')


def shop(extra='', *, chinese=False):
    current = (card('3_Day_Affinity_Booster', '3 Day Affinity Booster', '250', 'Hive-Drowned_Core')
               + card('Vosfor_Cache', '5 X Vosfor Cache', '90', 'Lastbloom_Signet')
               + card('Kuva', '5 X 20,000 Kuva') + extra)
    if not chinese:
        cards = current.replace('/wiki/', '/w/').replace('<div><div><a href=', '<div class="offeringsBox"><div><a href=')
        return ('<div><dl><dt>Weekly Rotation - Updated December, 21st</dt></dl>'
                f'<span class="loopTime">7D</span>{cards}</div>').encode()
    return ('<div><div><span data-longinterval="604800" data-options="no-leading-zeros loop">1天</span></div>'
            f'<div id="mw-customcollapsible-Wares">{current}</div>'
            f'<div id="mw-customcollapsible-Previously-Offered_Wares">{card("Forma", "Forma")}</div>'
            '<div id="mw-customcollapsible-Possible_Required_Resources">Chips</div></div>').encode()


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
        self.assertEqual(kuva, dict(name='Kuva', zhName='赤毒', count=20000, multiplier=5,
                                    costs=[dict(name='Hydraulystic Fluid', zhName='液压流体', count=40)]))
        self.assertEqual(cipher['costs'], [dict(name='Chips', zhName='筹码', count=10000)])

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

    def test_natahgasa_all_costs_and_independent_chinese_cards(self):
        source = shop().replace(b'>40</span></a>', b'>40</span></a><a href="/w/Chips"><img></a><a href="/w/Chips">200</a>')
        primary = parse('natahgasa', source)
        self.assertEqual(primary['offers'][-1]['costs'], [dict(name='Hydraulystic Fluid', zhName='液压流体', count=40),
                                                         dict(name='Chips', zhName='筹码', count=200)])
        diagnostic = parse('natahgasa', shop(chinese=True), diagnostic=True)
        self.assertEqual(len(diagnostic['offers']), 3)
        self.assertIn('少列 1 项', comparison('natahgasa', primary, diagnostic))
        with self.assertRaises(ValueError):
            parse('natahgasa', source.replace(b'>200</a>', b'>0</a>'))
        with self.assertRaises(ValueError):
            parse('natahgasa', shop(chinese=True))

    def test_chinese_candidate_sections(self):
        week = '<span data-longinterval="604800" data-options="loop">1天</span>'
        four = week.replace('604800', '345600')
        item = '<div><div><a>物品</a></div></div>'
        bodies = {
            'acrithis': f'<div id="mw-customcollapsible-Acrithis"><div>{week}</div>{item}'
                        f'<div>{four}</div>{item}</div>',
            'descendia': f'<div>{week}<div><h2 id="奖励">奖励</h2></div><ul><li>普通:'
                         '<ul><li>6层:<ul><li>物品</li></ul></li></ul></li></ul></div>',
            'tenet': f'<div><div>{item}</div><div>{four}</div></div>',
            'coda': f'<div>现售卖B轮{four}<table><tr><th>批次</th></tr>'
                    '<tr><td>B轮</td><td><a>物品</a></td></tr></table></div>',
        }
        results = {k: parse(k, body.encode(), diagnostic=True) for k, body in bodies.items()}
        self.assertEqual(results['acrithis']['candidates'], ['物品'])
        self.assertEqual(results['descendia']['candidatePools'][0]['floorLabel'], '6层')
        self.assertEqual(results['tenet']['candidates'], ['物品'])
        self.assertEqual(results['coda']['candidateBatches'], {'B轮': ['物品']})
        self.assertEqual(results['coda']['displayedBatch'], 'B')
        for key, body in bodies.items():
            with self.assertRaises(ValueError):
                parse(key, body.encode())

    def test_current_historical_and_unknown_names(self):
        body = shop(card('Violet_Archon_Shard', 'Violet Archon Shard', '200', 'Hive-Drowned_Core')
                    + card('Tauforged_Azure_Archon_Shard', 'Tauforged Azure Archon Shard')
                    + card('Riven_Splicer', 'Riven Splicer', '90', 'Sentient_Vitalizer')
                    + card('New_Item', 'New Item', '25', 'New_Cost'))
        offers = parse('natahgasa', body)['offers']
        self.assertEqual([o['zhName'] for o in offers], ['3 天经验值加成', '荧尘储藏箱', '赤毒',
                         '紫晶执刑官源力石', '蔚蓝执刑官 Tau 融造源力石', '裂罅熔接器', None])
        self.assertEqual(offers[5]['costs'][0]['zhName'], 'Sentient 活化剂')
        self.assertEqual(offers[6]['name'], 'New Item')
        self.assertEqual(offers[6]['costs'][0], dict(name='New Cost', count=25, zhName=None))

    def test_translations_match_links_not_positions(self):
        extra = card('New_Item', 'New Item', currency='New_Cost')
        body = shop(extra, chinese=True).decode().replace(
            '<a href="/wiki/New_Cost"><img>', '<a href="/wiki/New_Cost" title="新材料"><img alt="新材料">').replace(
            '<a href="/index.php?title=New_Item&amp;redlink=1">New Item', '<a href="/wiki/New_Item">新商品')
        resource = '<a href="/wiki/Other_Cost" title="另一种材料"><img></a>'
        body = body.replace('>Chips</div>', f'>{resource}</div>')
        names = parse('natahgasa', body.encode(), diagnostic=True)['names']
        self.assertEqual(names['offers'], {'New Item': '新商品'})
        self.assertEqual(names['costs'], {'New Cost': '新材料', 'Other Cost': '另一种材料'})
        conflict = body.replace('alt="新材料"', 'alt="不同译名"')
        self.assertNotIn('New Cost', parse('natahgasa', conflict.encode(), diagnostic=True)['names']['costs'])

    def run_collection(self, arguments, responses):
        with (patch('sys.argv', ['collect.py', '--browser', __file__, *arguments]), patch('collect.Chromium'),
              patch('collect.ChromiumOptions'), patch('collect.time.sleep'), patch('collect.print'),
              patch('collect.write') as write, patch('collect.read_article', side_effect=responses) as read,
              patch('playwright.sync_api.sync_playwright'), patch('collect.read_chinese_article', read)):
            result = main()
        urls = [call.args[1] for call in read.call_args_list]
        files = {call.args[0].stem: call.args[1] for call in write.call_args_list}
        return result, urls, files

    def test_challenge_stops_only_affected_site(self):
        result, urls, files = self.run_collection([], [CHALLENGE, shop(chinese=True), *([b'<div>bad</div>'] * 4)])
        self.assertEqual(result, 1)
        self.assertEqual(urls, [PAGES['acrithis'], ZH_PAGES['natahgasa'], *list(ZH_PAGES.values())[:-1]])
        self.assertEqual(files['status']['descendia'], 'not attempted')
        self.assertTrue(files['natahgasa.zh']['diagnosticOnly'])
        self.assertNotIn('natahgasa', files)

    def test_both_sites_in_default_and_partial_collection(self):
        _, urls, _ = self.run_collection([], [b'<div>bad</div>'] * 10)
        self.assertEqual(urls, [*PAGES.values(), ZH_PAGES['natahgasa'], *list(ZH_PAGES.values())[:-1]])
        _, urls, _ = self.run_collection(['--pages', 'coda'], [b'<div>bad</div>', CHALLENGE])
        self.assertEqual(urls, [PAGES['coda'], ZH_PAGES['coda']])
        result, _, files = self.run_collection(['--pages', 'natahgasa'], [shop(), CHALLENGE])
        self.assertEqual(result, 0)
        self.assertEqual(files['status']['natahgasa'], 'ok')
        self.assertNotIn('natahgasa.zh', files)
