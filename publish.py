"""将本次成功观测合并到独立版本中。旧观测永不因再次下载而延长有效期。"""
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from localization import language_names, supplement_names, wiki_names
from sources import NAME_FILE, PAGES, localize_natahgasa, read_names, validate_natahgasa

UTC = timezone.utc
ANCHORS = {'tenet': datetime(2015, 12, 3, tzinfo=UTC), 'coda': datetime(2026, 3, 25, tzinfo=UTC)}
TARGET = Path('data/latest/rotations.json')


def check_wares_label(label, seen):
    """英文站更新标签可能省略年份。只在已观测的本周日期内匹配，避免跨年和未来日期。"""
    match = re.fullmatch(r'([A-Za-z]+),? (\d{1,2})(?:st|nd|rd|th)?(?:,? (\d{4}))?', label)
    if not match:
        raise ValueError('invalid weekly update')
    today = seen.astimezone(UTC).date()
    for offset in range(today.weekday() + 1):
        day = today - timedelta(days=offset)
        if (match[1] == day.strftime('%B') and int(match[2]) == day.day
                and (not match[3] or int(match[3]) == day.year)):
            return
    raise ValueError('stale weekly update')


def observation(key, raw, now):
    source = PAGES[key]
    if (raw.get('diagnosticOnly') or raw['replay'] is not False or raw['schema'] != 1
            or raw['kind'] != key or raw['source'] != source):
        raise ValueError('unexpected source')
    seen = datetime.fromisoformat(raw['fetchedAt'])
    if not timedelta() <= now - seen < timedelta(hours=1):
        raise ValueError('invalid observation time')
    data = raw['data']
    if key in ANCHORS:
        anchor = ANCHORS[key]
        index = (seen - anchor).days // 4
        start = anchor + timedelta(days=index * 4)
        end = start + timedelta(days=4)
        batch = ('B' if index % 2 == 0 else 'A') if key == 'coda' else None
        if data['batch'] != batch or not data['weapons']:
            raise ValueError('wrong batch')
    elif key == 'natahgasa':
        validate_natahgasa(data['offers'])
        check_wares_label(data['dateLabel'], seen)
        day = seen.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        end = day + timedelta(days=7 - day.weekday())
        start = end - timedelta(days=7)
    else:
        fmt = '%B %d, %Y' if key == 'acrithis' else 'Week Of: %m/%d/%Y'
        label = datetime.strptime(data['dateLabel'], fmt).replace(tzinfo=UTC)
        start = label - timedelta(days=label.weekday())
        end = start + timedelta(days=7)
        if label > seen or not data['offers' if key == 'acrithis' else 'floors']:
            raise ValueError('invalid weekly report')
    if not start <= seen <= now < end:
        raise ValueError('stale observation')
    return dict(kind=key, source=source, observedAt=seen.isoformat(), expiry=end.isoformat(), data=data)


def wares_identity(data):
    # 同一轮的价格与数量不变时，卡片调序、材料调序、译名变动都不算新上报。
    return {offer['name']: (offer['count'], offer['multiplier'],
                           {cost['name']: cost['count'] for cost in offer['costs']})
            for offer in data['offers']}


def merge(previous, directory, now, *, names=None, lookup=None):
    if names is None:
        names = read_names()
    reports = {r['kind']: r for r in previous['reports']}
    status = json.loads((directory / 'status.json').read_text())
    for key in PAGES:
        if status.get(key) != 'ok':
            continue
        try:
            row = observation(key, json.loads((directory / (key + '.json')).read_text()), now)
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f'::warning::Skipped {key} ({type(error).__name__})')
            continue
        old = reports.get(key)
        if key == 'natahgasa':
            # 先验证英文来源、周次和字段，再从同轮中文记录与语言表补名称。
            supplement_names(names, row['data']['offers'], wiki_names(directory, status, now), lookup)
        if old:
            # 无上报日期的表沿用首次观测，商品位置调整也不能给旧周续期。
            if old['observedAt'] >= row['observedAt'] or old['data'] == row['data']:
                continue
            if key == 'natahgasa' and old['data']['dateLabel'] == row['data']['dateLabel']:
                if wares_identity(old['data']) == wares_identity(row['data']):
                    continue
        reports[key] = row
    # 补译名不视为重新观测，也不能让过期数据续期。
    if 'natahgasa' in reports:
        report = reports['natahgasa']
        reports['natahgasa'] = dict(report, data=localize_natahgasa(report['data'], names))
    return {'schema': 1, 'reports': list(reports.values())}


def save(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    with temporary.open('w', encoding='utf-8') as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


if __name__ == '__main__':
    previous = json.loads(TARGET.read_text()) if TARGET.exists() else {'schema': 1, 'reports': []}
    names = read_names()
    snapshot = merge(previous, Path('out'), datetime.now(UTC), names=names, lookup=language_names)
    if names != read_names():
        save(NAME_FILE, {key: dict(sorted(entries.items())) for key, entries in names.items()})
    if snapshot != previous:
        save(TARGET, snapshot)
    for report in snapshot['reports']:
        if report['kind'] == 'natahgasa':
            items = report['data']['offers']
            costs = [cost for item in items for cost in item['costs']]
            for section, entries in [('offers', items), ('costs', costs)]:
                localized = sum(bool(entry['zhName']) for entry in entries)
                print(f"Natahgasa snapshot {section}: {localized}/{len(entries)} localized, expiry={report['expiry']}")
