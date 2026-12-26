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
