"""读取指定的公开 Wiki 正文，校验响应与站内跳转。"""
from time import monotonic
from urllib.parse import urlsplit

from DrissionPage.errors import ContextLostError, ElementLostError


RATE_LIMITED = 42
TOO_LARGE = 43
ACCESS_DENIED = 44
MISSING_ARTICLE = 45
WRONG_PAGE = 46
CHALLENGE = 47
DOCUMENT_FAILED = 48


def read_article(tab, url, seconds, limit):
    """一次导航共享总预算。只接受目标文章的成功响应，验证页和错误页不清空缓存。"""
    deadline = monotonic() + seconds
    # 同一文章的长短标题只允许在本站互转，其他重定向均拒绝。
    requested = urlsplit(url)
    targets = {requested[:3]}
    for titles in [('/w/Eleanor_Nightingale', '/w/Eleanor'), ('/w/Descendia', '/w/The_Descendia')]:
        if requested.path in titles:
            targets.update(requested._replace(path=path)[:3] for path in titles)
    tab.listen.start(targets=True, res_type='Document')
    tab.get(url, retry=0, timeout=seconds / 2)
    status = None
    challenge = False
    while monotonic() < deadline:
        packet = tab.listen.wait(timeout=0.25, raise_err=False)
        if packet and urlsplit(packet.url)[:3] in targets:
            status = packet.response.status
            if status is None:
                continue
            if status == 429:
                return RATE_LIMITED
            challenged = packet.response.headers.get('cf-mitigated') == 'challenge'
            if challenged and not challenge:
                print(f'{requested.hostname} Cloudflare challenge (HTTP {status})', flush=True)
            challenge = challenged
        try:
            if status != 200 or challenge:
                continue
            article = tab.ele('css:#mw-content-text .mw-parser-output', timeout=1)
            if not article:
                continue
            body = article.html.encode('utf-8')
            if urlsplit(tab.url)[:3] not in targets:
                return WRONG_PAGE
            if len(body) > limit:
                return TOO_LARGE
            return body
        except (ContextLostError, ElementLostError):
            # 页面自行跳转时旧文档的元素失效，只等待新文档，不重复发起请求。
            continue
    if urlsplit(tab.url)[:3] not in targets:
        return WRONG_PAGE
    if challenge:
        return CHALLENGE
    if status == 403:
        return ACCESS_DENIED
    return MISSING_ARTICLE if status == 200 else DOCUMENT_FAILED


def read_chinese_article(context, url, seconds, limit):
    """中文站使用独立的 Playwright 上下文，每页一次导航，只接收目标正文。"""
    from playwright.sync_api import TimeoutError as PlaywrightTimeout

    page = context.new_page()
    target = urlsplit(url)
    status = None
    challenge = False

    def document(response):
        nonlocal status, challenge
        if response.frame != page.main_frame or response.request.resource_type != 'document':
            return
        status = response.status
        challenge = response.headers.get('cf-mitigated') == 'challenge'
        if challenge:
            print(f'{target.hostname} Cloudflare challenge (HTTP {status})', flush=True)

    page.on('response', document)
    deadline = monotonic() + seconds
    try:
        page.goto(url, wait_until='domcontentloaded', timeout=seconds * 1000)
        if status == 429:
            return RATE_LIMITED
        if status == 403 and not challenge:
            return ACCESS_DENIED
        article = page.locator('#mw-content-text .mw-parser-output').first
        article.wait_for(state='attached', timeout=max(1, (deadline - monotonic()) * 1000))
        body = article.inner_html(timeout=max(1, (deadline - monotonic()) * 1000)).encode('utf-8')
        if urlsplit(page.url)[:3] != target[:3]:
            return WRONG_PAGE
        if challenge:
            return CHALLENGE
        if status != 200:
            return DOCUMENT_FAILED
        if len(body) > limit:
            return TOO_LARGE
        return b'<div>' + body + b'</div>'
    except PlaywrightTimeout:
        if challenge:
            return CHALLENGE
        if status == 429:
            return RATE_LIMITED
        return MISSING_ARTICLE if status == 200 else DOCUMENT_FAILED
    finally:
        page.close()
