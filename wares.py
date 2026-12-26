"""娜塔喀萨商品卡片。按页面保留每项材料及数量，不跨站补齐。"""
import re
from urllib.parse import unquote, urlsplit

from sources import is_translation, localize_natahgasa, validate_natahgasa

NUMBER = r'(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]*)'


def text(node):
    return ' '.join(node.text_content().split())


def wiki_name(link, prefix):
    """图标链接提供独立物品名，避免把加成天数误读成数量。"""
    url = urlsplit(link.get('href', ''))
    if url.scheme or url.netloc or not url.path.startswith(prefix):
        raise ValueError('invalid wiki link')
    return unquote(url.path.removeprefix(prefix)).replace('_', ' ').strip()


def parse_cards(cards, prefix):
    offers = []
    for card in cards:
        # 两站都先列材料，再列商品。商品文字链接可能是编辑页，用图标的词条名校验。
        *icons, product = card.xpath('.//a[.//img]')
        *prices, label = card.xpath('.//a[not(.//img)]')
        costs = []
        for icon, price in zip(icons, prices, strict=True):
            resource = wiki_name(icon, prefix)
            amount = text(price)
            if wiki_name(price, prefix) != resource or not re.fullmatch(NUMBER, amount):
                raise ValueError('invalid wares cost')
            costs.append({'name': resource, 'count': int(amount.replace(',', ''))})
        name = wiki_name(product, prefix)
        match = re.fullmatch(rf'(?:({NUMBER})\s*[xX×]\s*)?(?:({NUMBER})\s+)?{re.escape(name)}', text(label))
        if not match and prefix == '/wiki/' and wiki_name(label, prefix) == name:
            # 中文页可能已翻译商品标题，身份仍来自两个相同的词条链接。
            match = re.fullmatch(rf'(?:({NUMBER})\s*[xX×]\s*)?(?:({NUMBER})\s+)?(.+)', text(label))
            if match and not is_translation(match[3]):
                match = None
        if not match:
            raise ValueError('invalid wares label')
        offers.append({'name': name, 'count': int((match[2] or '1').replace(',', '')),
                       'multiplier': int((match[1] or '1').replace(',', '')), 'costs': costs})
    validate_natahgasa(offers)
    return offers


def weekly_wares(root):
    # 同页还有往期商品和候选资源，只允许有更新标签的周轮换区。
    header, = root.xpath('//dt[starts-with(normalize-space(.), "Weekly Rotation")]')
    match = re.fullmatch(r'Weekly Rotation\s*[-–—]\s*Updated\s+(.+)', text(header))
    section = header.getparent().getparent()
    if not match or section.xpath('.//span[@class="loopTime"]/text()') != ['7D']:
        raise ValueError('unexpected wares interval')
    cards = section.xpath('./div[@class="offeringsBox"]')
    return localize_natahgasa({'dateLabel': match[1], 'offers': parse_cards(cards, '/w/')})
