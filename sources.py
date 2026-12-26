"""发布任务只使用标准库，中文站仅供采集阶段诊断。"""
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
