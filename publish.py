"""将本次成功观测合并到独立版本中。旧观测永不因再次下载而延长有效期。"""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

UTC = timezone.utc
PAGES = {'acrithis': 'Acrithis/Current_Offerings', 'descendia': 'The_Descendia',
         'tenet': 'Ergo_Glast', 'coda': 'Eleanor'}
ANCHORS = {'tenet': datetime(2015, 12, 3, tzinfo=UTC), 'coda': datetime(2026, 3, 25, tzinfo=UTC)}
TARGET = Path('data/latest/rotations.json')


def observation(key, raw, now):
    source = 'https://wiki.warframe.com/w/' + PAGES[key]
    if (raw['replay'] is not False or raw['schema'] != 1 or raw['kind'] != key or raw['source'] != source):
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


def merge(previous, directory, now):
    reports = {r['kind']: r for r in previous['reports']}
    status = json.loads((directory / 'status.json').read_text())
    for key in PAGES:
        if status.get(key) != 'ok':
            continue
        try:
            row = observation(key, json.loads((directory / (key + '.json')).read_text()), now)
        except (ValueError, KeyError, TypeError) as error:
            print(f'::warning::Skipped {key} ({type(error).__name__})')
            continue
        old = reports.get(key)
        # 无上报日期的武器表沿用首次观测，跨轮未改的表不能算新一轮。
        if old and (old['data'] == row['data'] or old['observedAt'] >= row['observedAt']):
            continue
        reports[key] = row
    return {'schema': 1, 'reports': list(reports.values())}


if __name__ == '__main__':
    previous = json.loads(TARGET.read_text()) if TARGET.exists() else {'schema': 1, 'reports': []}
    snapshot = merge(previous, Path('out'), datetime.now(UTC))
    if snapshot != previous:
        TARGET.parent.mkdir(parents=True, exist_ok=True)
        temporary = TARGET.with_suffix('.tmp')
        with temporary.open('w', encoding='utf-8') as stream:
            json.dump(snapshot, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(TARGET)
