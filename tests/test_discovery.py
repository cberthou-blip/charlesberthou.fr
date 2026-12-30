"""Contrôle des nouveaux liens, des entités et du périmètre d’IndexNow."""
import json
from html import escape
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build
import indexnow
from test_site import Document
from site_config import SITE_URL


def graph(page):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page)[1])['@graph']


class DiscoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = build.build()
        cls.pages = indexnow.pages(cls.out['sitemap.xml'])

    def test_profile_and_verification(self):
        profile = self.out['a-propos/index.html']
        self.assertIn('href="/a-propos/" aria-current="page"', profile)
        self.assertEqual(Document(profile).headings.count('h1'), 1)
        self.assertEqual(graph(profile)[0]['mainEntity']['@id'], build.AUTHOR_ID)
        for file in self.pages:
            html = self.out[file]
            self.assertEqual('msvalidate.01' in html, file == 'index.html')
            self.assertIn('/a-propos/', Document(html).links)
            author = next(n for n in graph(html) if n['@type'] == 'Person')
            self.assertEqual(author['url'], build.ABOUT_URL)
            self.assertIn(author['sameAs'][0], profile)

    def test_guide_answers_and_reading_links(self):
        for file in self.pages:
            if not file.startswith('ressources/') or file.count('/') != 2:
                continue
            html = self.out[file]
            related = [s for s in Document(html).links if s.startswith('/articles/') and s != '/articles/']
            self.assertTrue(related, file)
            questions = graph(html)[0]['hasPart']
            self.assertGreaterEqual(len(questions), 2)
            for q in questions:
                self.assertIn(q['@id'].split('#')[1], Document(html).ids)
                for value in (q['name'], q['acceptedAnswer']['text']):
                    self.assertIn(escape(value), html)
                    self.assertIn(value, self.out['llms-full.txt'])

    def test_article_index_and_audio_links(self):
        for file, url in self.pages.items():
            if file.count('/') != 2 or not file.startswith('articles/'):
                continue
            self.assertIn('](' + url + ')', self.out['llms.txt'])
            page = self.out[file]
            nodes = graph(page)
            if 'mentions' in nodes[0]:
                target = nodes[0]['mentions']['@id'].split('#')[0].removeprefix(SITE_URL)
                self.assertIn(target, Document(page).links)
            if '<audio ' in page:
                self.assertEqual(nodes[0]['audio']['@id'], url + '#audio')
            for n in nodes:
                if n['@type'] == 'PodcastEpisode':
                    self.assertEqual(n['associatedMedia']['@id'], nodes[0]['audio']['@id'])
                    self.assertTrue(set(n['sameAs']) <= set(Document(page).links))

    def test_no_submission_before_deployment(self):
        with patch.object(indexnow, 'published', return_value=False), patch.object(indexnow, 'urlopen') as send:
            with self.assertRaises(RuntimeError):
                indexnow.notify(self.pages, [], 0)
            send.assert_not_called()

    def test_targeted_notification_and_foreign_host_rejected(self):
        with self.assertRaises(ValueError):
            indexnow.pages('<urlset><url><loc>https://invalid.example/</loc></url></urlset>')
        with patch.object(indexnow, 'published', return_value=True), patch.object(indexnow, 'urlopen') as send:
            send.return_value.__enter__.return_value.status = 200
            indexnow.notify({'index.html': SITE_URL + '/'}, [], 0)
            self.assertEqual(json.loads(send.call_args.args[0].data)['urlList'], [SITE_URL + '/'])
