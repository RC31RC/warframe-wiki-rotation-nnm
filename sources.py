"""轮换来源和校验规则。发布任务只使用标准库。"""
import json
import re
from pathlib import Path
from urllib.parse import quote

PAGES = {
    'acrithis': 'https://wiki.warframe.com/w/Acrithis/Current_Offerings',
    'descendia': 'https://wiki.warframe.com/w/The_Descendia',
    'tenet': 'https://wiki.warframe.com/w/Ergo_Glast',
    'coda': 'https://wiki.warframe.com/w/Eleanor',
    'natahgasa': 'https://wiki.warframe.com/w/Natahgasa',
}
ZH_PAGES = {
    key: 'https://warframe.huijiwiki.com/wiki/' + quote(title)
    for key, title in {
        'acrithis': '言录使', 'descendia': '沉沦之地', 'tenet': '佩兰数列',
        'coda': '埃莉诺', 'natahgasa': '娜塔喀萨',
    }.items()
}


NAME_FILE = Path(__file__).parent / 'data/natahgasa.zh-CN.json'


def read_names():
    return json.loads(NAME_FILE.read_text(encoding='utf-8'))


def is_translation(value):
    """仅接收有中文、无标记和控制字符的短名称。"""
    return (isinstance(value, str) and 0 < len(value) <= 100 and value == value.strip()
            and value.isprintable() and re.search('[一-鿿]', value) is not None
            and not any(part in value for part in ('<', '>', '页面不存在', '未知', '待翻译')))


def localize_natahgasa(data, names=None):
    """仅按已核对的英文名补充中文，未知名称保留原值且 zhName 为空。"""
    if names is None:
        names = read_names()
    offers = []
    for offer in data['offers']:
        costs = [dict(cost, zhName=names['costs'].get(cost['name'])) for cost in offer['costs']]
        offers.append(dict(offer, zhName=names['offers'].get(offer['name']), costs=costs))
    return dict(data, offers=offers)


def validate_natahgasa(offers):
    """轮换商品数量可变，两个常驻商品用来发现缺行，不能自行补齐。"""
    if not isinstance(offers, list) or not 3 <= len(offers) <= 9:
        raise ValueError('invalid weekly wares')
    names = set()
    for offer in offers:
        costs = offer['costs']
        if not isinstance(costs, list) or not costs:
            raise ValueError('missing costs')
        for item in [offer, *costs]:
            name = item['name']
            if not isinstance(name, str) or not name.strip() or len(name) > 120:
                raise ValueError('invalid ware or resource')
            if type(item['count']) is not int or not 1 <= item['count'] <= 999999999:
                raise ValueError('invalid ware quantity')
        if type(offer['multiplier']) is not int or not 1 <= offer['multiplier'] <= 999999999:
            raise ValueError('invalid multiplier')
        if len({cost['name'] for cost in costs}) != len(costs):
            raise ValueError('duplicate resource')
        names.add(offer['name'])
    if len(names) != len(offers) or not {'Vosfor Cache', 'Kuva'} <= names:
        raise ValueError('incomplete or duplicate wares')
