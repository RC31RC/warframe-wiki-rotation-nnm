"""灰机 Wiki 的候选池、倒计时以及与英文页的差异，只随运行产物保留。"""
import re

from wares import parse_cards, text


def parse_chinese(key, root):
    interval = '345600' if key in ('tenet', 'coda') else '604800'
    timer, = root.xpath('//span[@data-longinterval=$seconds]', seconds=interval)
    if 'loop' not in timer.get('data-options', '').split():
        raise ValueError('unexpected countdown')
    data = {'intervalSeconds': int(interval), 'countdown': text(timer)}
    if key == 'natahgasa':
        wares, = root.xpath('//*[@id="mw-customcollapsible-Wares"]')
        if timer.getparent().getparent() != wares.getparent():
            raise ValueError('unrelated countdown')
        data['offers'] = parse_cards(wares.xpath('./div'), '/wiki/')
    elif key == 'acrithis':
        if timer.getparent().getparent().get('id') != 'mw-customcollapsible-Acrithis':
            raise ValueError('unexpected shop')
        # 周轮换后面还有两个日轮换区，到下一个倒计时就结束。
        candidates = []
        for card in timer.getparent().itersiblings('div'):
            if card.xpath('.//span[@data-longinterval]'):
                break
            label, = card.xpath('./div[last()]/a')
            candidates.append(text(label))
        data['candidates'] = candidates
    elif key == 'descendia':
        groups = root.xpath('//h2[@id="奖励"]/../following-sibling::ul[1]/li')
        data['candidatePools'] = [
            {'mode': text(group).split(':', 1)[0], 'floorLabel': (pool.text or '').strip(' \n:、'),
             'candidates': [text(item) for item in pool.xpath('./ul/li')]}
            for group in groups for pool in group.xpath('./ul/li')
        ]
    elif key == 'tenet':
        labels = timer.xpath('../preceding-sibling::div[1]/div/div[last()]/a')
        data['candidates'] = [text(label) for label in labels]
    elif key == 'coda':
        match = re.search(r'现售卖([AB])轮', text(timer.getparent()))
        data['displayedBatch'] = match[1] if match else None
        rows = root.xpath('//table[.//th[normalize-space(.)="批次"]]//tr[td]')
        data['candidateBatches'] = {
            text(row.xpath('./td')[0]): [text(a) for a in row.xpath('./td//a[not(.//img)]')]
            for row in rows
        }
    if not all(data.values()):
        raise ValueError('missing diagnostic section')
    return data


def comparison(key, primary, diagnostic):
    """只比对相同字段，中文站缺少的材料不能按零计价。"""
    if primary is None:
        return '英文页未采集成功'
    if key == 'coda':
        return f"英文批次 {primary['batch']}，中文页面显示 {diagnostic['displayedBatch']}"
    if key == 'natahgasa':
        english = {o['name']: o for o in primary['offers']}
        chinese = {o['name']: o for o in diagnostic['offers']}
        if english.keys() != chinese.keys():
            return '两站商品名单不同'
        missing = 0
        for name, item in english.items():
            other = chinese[name]
            if (item['count'], item['multiplier']) != (other['count'], other['multiplier']):
                return '两站商品数量不同'
            if any(cost not in item['costs'] for cost in other['costs']):
                return '两站材料或价格不同'
            missing += len(item['costs']) - len(other['costs'])
        return f'两站 {len(english)} 件商品一致，中文页少列 {missing} 项材料'
    return '中文页仅记录候选和倒计时'
