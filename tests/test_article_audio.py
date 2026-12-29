"""Le lecteur ne change que les pages pour lesquelles il existe une piste locale."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build
from test_site import Document


class ArticleAudioTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for folder in ('templates', 'content', 'assets'):
            shutil.copytree(ROOT / folder, self.root / folder,
                            ignore=shutil.ignore_patterns('audio'))
        self.track = self.root / 'assets/passage/audio/travail.mp3'
        self.track.parent.mkdir(parents=True, exist_ok=True)
        self.patch = patch.object(build, 'ROOT', self.root)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.edition = {'slug': 'travail', 'title': 'Un « titre » & "autre"'}

    def test_only_the_article_with_an_audio_file_changes(self):
        before = build.build()
        key = 'articles/travail/index.html'
        self.assertNotIn('article-audio', before[key])
        self.assertNotIn('<audio', before[key])
        self.track.write_bytes(b'ID3-test')
        after = build.build()
        self.assertEqual([k for k in after if after[k] != before[k]], [key])
        page = after[key]
        self.assertLess(page.index('class="article-lead"'), page.index('<audio '))
        self.assertLess(page.index('<audio '), page.index('class="article-cover"'))
        self.assertIn('article-audio.css?v=', page)
        self.assertIn('article-audio.js?v=', page)
        doc = Document(page)
        self.assertEqual(len(doc.ids), len(set(doc.ids)))
        controls = [attrs for tag, attrs in doc.tags if tag == 'audio']
        self.assertEqual(len(controls), 1)
        self.assertIn('controls', controls[0])
        self.assertNotIn('autoplay', controls[0])
        self.assertTrue(controls[0]['src'].startswith('/assets/passage/audio/travail.mp3?v='))
        self.assertIn(controls[0]['src'], doc.links)
        self.assertIn('preload="metadata"', page)

    def test_player_distinguishes_episode_from_show_and_escapes_urls(self):
        self.track.write_bytes(b'ID3-test')
        urls = [url for name, url in build.PODCASTS.values()]
        player = build.article_audio(self.edition)
        self.assertIn('Retrouver le podcast sur', player)
        self.assertEqual(Document(player).links[-3:], urls)
        episode = 'https://podcasts.apple.com/fr/podcast/test/id123?i=456&l=fr'
        player = build.article_audio(dict(self.edition, podcast_links={'applepodcasts': episode}))
        self.assertIn('Écouter aussi sur', player)
        self.assertIn('i=456&amp;l=fr', player)
        self.assertEqual(Document(player).links[-1], episode)
        self.assertFalse(set(urls) & set(Document(player).links))

    def test_podcast_links_reject_an_untrusted_destination(self):
        for value in ('javascript:alert(1)', 'https://open.spotify.com.example.org/show/test'):
            with self.assertRaises(ValueError):
                build.podcast_links({'spotify': value})

    def test_show_logos_have_accessible_names_and_protected_links(self):
        doc = Document(build.podcast_links(icons=True))
        links = [attrs for tag, attrs in doc.tags if tag == 'a']
        self.assertEqual(len(links), 3)
        for link, (name, url) in zip(links, build.PODCASTS.values()):
            self.assertIn(name, link['aria-label'])
            self.assertEqual(link['href'], url)
            self.assertIn('noopener', link['rel'])

    def test_waveform_matches_recording_and_is_safe(self):
        self.track.write_bytes(b'ID3-test')
        info = {'duration': 63.65, 'peaks': [3, 10, 100],
                'version': sha256(self.track.read_bytes()).hexdigest()[:10]}
        data = self.track.with_suffix('.json')
        data.write_text(json.dumps(info))
        html = build.article_audio(self.edition)
        self.assertIn('1 min 4 s', html)
        self.assertIn('data-peaks="3,10,100"', html)
        self.assertIn('preload="none"', html)
        self.assertIn('&amp; &quot;autre&quot;', html)
        for bad in ({'version': 'old'}, {'duration': -1}, {'peaks': ['"']},
                    {'peaks': [0, 101]}, {'peaks': []}):
            data.write_text(json.dumps({**info, **bad}))
            with self.assertRaises(ValueError):
                build.article_audio(self.edition)

    def test_empty_files_and_invalid_slugs_are_rejected(self):
        self.track.touch()
        with self.assertRaises(ValueError):
            build.article_audio(self.edition)
        with self.assertRaises(ValueError):
            build.article_audio({'slug': '../travail'})
