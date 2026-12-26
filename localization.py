"""补充娜塔喀萨的中文名。这里只接收本轮英文页实际出现的物品键。"""
import gzip
import hashlib
import json
from datetime import datetime, timedelta
from http.client import HTTPException
from urllib.request import urlopen

from sources import ZH_PAGES, is_translation

# 中文 Wiki 的商品标题经常也是英文，仅有缺项时才查同一份已核对的游戏语言表。
LANGUAGE_URL = ('https://cdn.jsdelivr.net/gh/RC31RC/warframe-datasource-nnm@'
                '5fb937ced0d3e6b51ea4a7e38227843c351fd515/data/latest/reference/language-strings.json.gz')
LANGUAGE_SHA256 = 'fd8bccb0aecf0317458f358ef62e23462bafae6d1b0a75cc658a7abcbd62e470'


def language_names(missing):
    """校验固定版本后只取中英对应唯一的完整名称，不用模糊搜索。"""
    with urlopen(LANGUAGE_URL, timeout=15) as response:
        body = response.read(10 * 1024 * 1024)
    if hashlib.sha256(body).hexdigest() != LANGUAGE_SHA256:
        raise ValueError('unexpected language snapshot')
    requested = {name.casefold() for name in missing}
    candidates = {}
    for entry in json.loads(gzip.decompress(body)).values():
        key = (entry.get('text') or '').strip().casefold()
        value = entry.get('zhText')
        if key in requested and is_translation(value):
            candidates.setdefault(key, set()).add(value)
    return {name: next(iter(candidates[name.casefold()])) for name in missing
            if len(candidates.get(name.casefold(), ())) == 1}


def wiki_names(directory, status, now):
    """不使用上次遗留、回放、其他站点或超过本次采集窗口的文件。"""
    if status.get('natahgasa.zh') != 'ok':
        return {}
    try:
        raw = json.loads((directory / 'natahgasa.zh.json').read_text(encoding='utf-8'))
        if (raw['schema'] != 1 or raw['kind'] != 'natahgasa' or raw['source'] != ZH_PAGES['natahgasa']
                or raw['diagnosticOnly'] is not True or raw['replay'] is not False
                or not timedelta() <= now - datetime.fromisoformat(raw['fetchedAt']) < timedelta(hours=1)):
            raise ValueError('invalid Chinese observation')
        names = raw['data']['names']
        if not all(isinstance(names[key], dict) for key in ('costs', 'offers')):
            raise ValueError('invalid Chinese names')
        return names
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f'::warning::Skipped Chinese names ({type(error).__name__})')
        return {}


def supplement_names(names, offers, chinese, lookup):
    """已存名称优先。只补缺项，不允许候选池增加商品或改写材料。"""
    keys = {'offers': {item['name'] for item in offers},
            'costs': {cost['name'] for item in offers for cost in item['costs']}}
    missing = []
    for section, active in keys.items():
        for key in sorted(active - names[section].keys()):
            value = chinese.get(section, {}).get(key)
            if is_translation(value):
                names[section][key] = value
            else:
                missing.append((section, key))
    if not missing:
        return
    reference = {}
    if lookup:
        try:
            reference = lookup({key for _, key in missing})
        except (OSError, ValueError, EOFError, HTTPException) as error:
            print(f'::warning::Language reference unavailable ({type(error).__name__})')
    for section, key in missing:
        if key in reference:
            names[section][key] = reference[key]
        else:
            print(f'::warning::Natahgasa missing translation in {section}: {key!r}')
