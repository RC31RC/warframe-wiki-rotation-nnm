"""只生成结构化轮换观测。不能从抓取时间推断玩家的上报时间。"""
import argparse
import json
import os
import re
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from lxml import html
from DrissionPage import Chromium, ChromiumOptions

from browser import read_article, RATE_LIMITED, CHALLENGE, ACCESS_DENIED
from diagnostics import comparison, parse_chinese
from sources import PAGES, ZH_PAGES
from wares import text, weekly_wares

FILES = {
    'acrithis': 'Acrithis', 'descendia': 'Descendia', 'tenet': 'Ergo_Glast',
    'coda': 'Eleanor_Nightingale', 'natahgasa': 'Natahgasa',
}
ELEMENTS = {'Cold', 'Electricity', 'Heat', 'Impact', 'Magnetic', 'Radiation', 'Toxin'}
LIMIT = 3 * 1024 * 1024


def reward(value, offer=False):
    if value in ('', '?', '—', '-', 'TBA'):
        return None
    sep = r'\s+(?:[x×]\s*)?' if offer else r'\s*[x×]\s*'
    match = re.fullmatch(r'([1-9][0-9,]*)' + sep + r'(.+)', value)
    name, count = (match[2], int(match[1].replace(',', ''))) if match else (value, 1)
    if not name or len(name) > 120 or count > 999999999:
        raise ValueError('invalid reward')
    return {'name': name, 'count': count}


def parse(key, body, *, diagnostic=False):
    if not body or len(body) > LIMIT:
        raise ValueError('invalid size')
    root = html.fromstring(body.decode('utf-8'))
    if diagnostic:
        return parse_chinese(key, root)
    if key == 'natahgasa':
        return weekly_wares(root)
    if key == 'acrithis':
        lines = [text(p) for p in root.xpath('.//p') if text(p).startswith('Currently reported')]
        line, = lines
        match = re.fullmatch(r'Currently reported(?: \(as of ([^)]*)\))?\s*:\s*(.+)', line)
        if not match:
            raise ValueError('invalid report')
        offers = [reward(v, True) for v in re.split(r',\s+', match[2].rstrip('.'))]
        if len(offers) != 5 or None in offers or len({o['name'] for o in offers}) != 5:
            raise ValueError('incomplete offers')
        return {'dateLabel': match[1], 'offers': offers}
    candidates = []
    for table in root.xpath('//table'):
        rows = [[text(c) for c in tr.xpath('./th|./td')] for tr in table.xpath('./tbody/tr|./thead/tr|./tr')]
        for i, row in enumerate(rows):
            if key == 'descendia' and row[:1] == ['#'] and 'Normal Reward' in row and 'Steel Path Reward' in row:
                normal, steel = row.index('Normal Reward'), row.index('Steel Path Reward')
                floors = [{'floor': int(r[0]), 'normal': reward(r[normal]), 'steelPath': reward(r[steel])}
                          for r in rows[i+1:] if r and r[0].isdigit()]
                if [f['floor'] for f in floors] != list(range(1, 22)):
                    raise ValueError('incomplete floors')
                rewards = [f for f in floors if f['normal'] or f['steelPath']]
                if not rewards:
                    raise ValueError('empty floors')
                label = next((r[0] for r in rows[:i] if r and r[0].startswith('Week Of:')), None)
                candidates.append({'dateLabel': label, 'floors': rewards})
            if key not in ('tenet', 'coda') or row[1:] != ['Element', 'Bonus %']:
                continue
            header = re.fullmatch(r'Weapon(?: \(Batch ([AB])\))?', row[0])
            if not header or bool(header[1]) != (key == 'coda'):
                continue
            weapons = []
            for name, element, value in rows[i+1:]:
                if element not in ELEMENTS or not re.fullmatch(r'\d{2}(?:\.\d{1,2})?%', value):
                    raise ValueError('invalid bonus')
                bonus = float(value[:-1])
                if not name or not 25 <= bonus <= 60:
                    raise ValueError('invalid weapon')
                weapons.append({'name': name, 'element': element.upper(), 'bonusPercent': bonus})
            if len(weapons) != (7 if key == 'coda' else 5) or len({w['name'] for w in weapons}) != len(weapons):
                raise ValueError('incomplete weapons')
            candidates.append({'batch': header[1], 'weapons': weapons})
    result, = candidates
    return result


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False, encoding='utf-8') as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(stream.name, path)
    finally:
        if 'stream' in locals():
            Path(stream.name).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fixtures', type=Path)
    parser.add_argument('--browser', default=os.getenv('CHROME_BIN'))
    parser.add_argument('--pages', nargs='+', choices=PAGES, default=list(PAGES))
    args = parser.parse_args()
    directory = Path('replay' if args.fixtures else 'out')
    browser = None
    keys = list(dict.fromkeys(args.pages))
    report = dict.fromkeys([key + suffix for suffix in ('', '.zh') for key in keys], 'not attempted')
    primary = {}
    try:
        if not args.fixtures:
            if not args.browser or not Path(args.browser).is_file():
                parser.error('Specify a full Chromium executable with --browser')
            browser = Chromium(ChromiumOptions(read_file=False).auto_port().headless(False).set_browser_path(args.browser))
        # 同一浏览器依次访问两站，验证失败仅停止本站，绝不拿另一站的内容替代。
        for suffix, pages in [('', PAGES), ('.zh', ZH_PAGES)]:
            diagnostic = bool(suffix)
            for index, key in enumerate(keys):
                name = key + suffix
                url = pages[key]
                try:
                    if args.fixtures:
                        body = (args.fixtures / (FILES[key] + suffix + '.html')).read_bytes()
                    else:
                        if diagnostic or index:
                            time.sleep(6)
                        body = read_article(browser.latest_tab, url, 85, LIMIT)
                        if isinstance(body, int):
                            report[name] = f'browser exit {body}'
                            if body in (RATE_LIMITED, CHALLENGE, ACCESS_DENIED):
                                break
                            continue
                    data = parse(key, body, diagnostic=diagnostic)
                    payload = {'schema': 1, 'source': url, 'kind': key, 'replay': bool(args.fixtures),
                               'fetchedAt': None if args.fixtures else datetime.now(timezone.utc).isoformat(),
                               'data': data}
                    if diagnostic:
                        payload['diagnosticOnly'] = True
                        payload['comparison'] = comparison(key, primary.get(key), data)
                    write(directory / (name + '.json'), payload)
                    if not diagnostic:
                        primary[key] = data
                    report[name] = 'ok'
                except Exception as failure:
                    report[name] = type(failure).__name__
                finally:
                    print(name, report[name], flush=True)
    finally:
        write(directory / 'status.json', report)
        if browser:
            browser.quit()
    # 诊断站的故障显示在任务摘要，不阻塞英文数据。
    return int(any(report[key] != 'ok' for key in keys))


if __name__ == '__main__':
    raise SystemExit(main())
