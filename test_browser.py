import unittest
from unittest.mock import Mock, patch

from browser import CHALLENGE, RATE_LIMITED, read_article
from sources import PAGES


class TestBrowser(unittest.TestCase):
    def fetch(self, responses):
        url = PAGES['acrithis']
        tab = Mock(url=url)
        tab.listen.wait.side_effect = [Mock(url=url, response=Mock(status=status, headers=headers))
                                       for status, headers in responses]
        tab.ele.return_value.html = '<p>article</p>'
        with (patch('browser.monotonic', side_effect=[0] + [1] * len(responses) + [86]),
              patch('browser.print')):
            result = read_article(tab, url, 85, 1024)
        tab.get.assert_called_once_with(url, retry=0, timeout=42.5)
        return result

    def test_challenge_without_verified_document(self):
        self.assertEqual(self.fetch([(403, {'cf-mitigated': 'challenge'}), (None, None)]), CHALLENGE)

    def test_browser_completes_navigation_after_challenge(self):
        result = self.fetch([(403, {'cf-mitigated': 'challenge'}), (200, {})])
        self.assertEqual(result, b'<p>article</p>')

    def test_rate_limit(self):
        self.assertEqual(self.fetch([(429, {})]), RATE_LIMITED)


class TestChineseBrowser(unittest.TestCase):
    def fetch(self, statuses, *, wrong_page=False):
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
        from browser import read_chinese_article
        from sources import ZH_PAGES

        url = ZH_PAGES['natahgasa']
        context = Mock()
        page = context.new_page.return_value
        page.url = url if not wrong_page else ZH_PAGES['coda']
        article = page.locator.return_value.first
        article.inner_html.return_value = '<p>article</p>'

        def navigate(*args, **kwargs):
            callback = page.on.call_args.args[1]
            for code in statuses:
                response = Mock(frame=page.main_frame, status=code,
                                headers={'cf-mitigated': 'challenge'} if code == 403 else {})
                response.request.resource_type = 'document'
                callback(response)
            if statuses[-1] != 200:
                article.wait_for.side_effect = PlaywrightTimeout('expired')

        page.goto.side_effect = navigate
        with patch('browser.print'):
            result = read_chinese_article(context, url, 85, 1024)
        page.goto.assert_called_once()
        page.close.assert_called_once()
        return result

    def test_document_must_be_verified_and_from_same_page(self):
        from browser import WRONG_PAGE
        self.assertEqual(self.fetch([403]), CHALLENGE)
        self.assertEqual(self.fetch([429]), RATE_LIMITED)
        self.assertEqual(self.fetch([200], wrong_page=True), WRONG_PAGE)
        self.assertEqual(self.fetch([403, 200]), b'<div><p>article</p></div>')
