"""Contrôles de publication et d’intégrité. python3 -m unittest discover -s tests"""
import copy
from html import escape
from html.parser import HTMLParser
import json
import re
import shutil
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build
import resources


class Document(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.ids = []
        self.links = []
        self.references = []
        self.headings = []
        self.tags = []
        self.prompts = []
        self._prompt = None
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag == 'pre':
            self._prompt = ''
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        if tag in ('h1', 'h2', 'h3', 'h4', 'h5'):
            self.headings.append(tag)
        if tag == 'a':
            self.links.append(attrs.get('href', ''))
        for attr in ('aria-labelledby', 'aria-describedby'):
            self.references.extend(attrs.get(attr, '').split())

    def handle_data(self, data):
        if self._prompt is not None:
            self._prompt += data

    def handle_endtag(self, tag):
        if tag == 'pre' and self._prompt is not None:
            self.prompts.append(self._prompt)
            self._prompt = None


class ResourcesTest(unittest.TestCase):
    def setUp(self):
        self.item = {
            'slug': 'exemple', 'published': True, 'title': 'Exemple de recette technique',
            'summary': 'Contenu de test uniquement',
            'paragraphs': ['Une méthode documentée'],
            'prompts': [{'title': 'Prompt de test', 'text': 'Une ligne\nUne autre ligne'}],
        }

    def data(self, *items):
        return {'updated': '2026-10-21', 'resources': list(items)}

    def test_drafts_are_excluded(self):
        draft = {'slug': 'brouillon', 'published': False}
        self.assertEqual(resources.validate(self.data(draft), ROOT)[1], [])
        self.assertEqual(resources.validate(self.data({'slug': 'sans-publication'}), ROOT)[1], [])

    def test_publication_requires_real_content(self):
        item = {k: v for k, v in self.item.items() if k not in ('paragraphs', 'prompts')}
        with self.assertRaises(ValueError):
            resources.validate(self.data(item), ROOT)

    def test_duplicate_anchors_are_rejected(self):
        with self.assertRaises(ValueError):
            resources.validate(self.data(self.item, self.item), ROOT)

    def test_executable_and_missing_links_are_rejected(self):
        for url in ('javascript:alert(1)', '//example.com', 'data:text/html,test',
                    '/assets/resources/%2e%2e/secret', '/assets/resources/absent.pdf'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                resources.resource_url(url, ROOT)
        self.assertEqual(resources.resource_url('https://example.com/doc.pdf', ROOT), 'https://example.com/doc.pdf')

    def test_local_documents_must_exist(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / 'assets/resources'
            folder.mkdir(parents=True)
            (folder / 'guide.txt').write_text('Document de test')
            self.assertEqual(resources.resource_url('/assets/resources/guide.txt', root), '/assets/resources/guide.txt')

    def test_text_is_escaped_and_prompt_line_breaks_survive(self):
        item = copy.deepcopy(self.item)
        item['prompts'][0]['text'] = '<script>alert("test")</script>\nDeuxième ligne & suite'
        html = resources.render_resource(item, lambda path: path)
        self.assertNotIn('<script>', html)
        self.assertIn('&lt;script&gt;', html)
        self.assertIn('\nDeuxième ligne &amp; suite', html)
        self.assertIn('<details class="resource-details">', html)
        self.assertIn(' hidden>', html)

    def test_unknown_kinds_and_icons_are_rejected(self):
        for field, value in (('kind', 'autre'), ('icon', 'absent'), ('icon', '<svg onload="alert(1)">')):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                resources.validate(self.data({**self.item, field: value}), ROOT)

    def guide(self):
        return {
            'result': 'Un résultat à vérifier', 'preparation': ['Un document'],
            'tools': [{'name': 'Outil', 'role': 'Lire le document', 'url': 'https://example.com/'}],
            'steps': [{'title': 'Première étape', 'text': 'Contrôler la source'}],
            'checks': ['Le résultat correspond à la source'],
        }

    def test_guides_reject_incomplete_instructions_and_unsafe_links(self):
        base = self.guide()
        invalid = [None, {}, {**base, 'steps': []}, {**base, 'preparation': []},
                   {**base, 'checks': ['']}, {**base, 'tools': [{'name': 'Outil'}]},
                   {**base, 'start': None}, {**base, 'start': {'where': 'Ici'}},
                   {**base, 'extension': ''},
                   {**base, 'extension_title': 'Un titre sans contenu'},
                   {**base, 'extension': 'Un suivi', 'extension_title': ''},
                   {**base, 'steps': [{'title': 'Étape', 'text': 12}]},
                   {**base, 'tools': [{'name': 'Outil', 'role': 'Lire', 'url': 'javascript:alert(1)'}]}]
        for guide in invalid:
            with self.subTest(guide=guide), self.assertRaises(ValueError):
                resources.validate(self.data({**self.item, 'guide': guide}), ROOT)
        with self.assertRaises(ValueError):
            resources.validate(self.data({**self.item, 'guide': base, 'prompts': []}), ROOT)

    def test_guide_text_is_escaped_and_readable_without_javascript(self):
        guide = self.guide()
        guide['steps'][0]['text'] = '<script>alert(1)</script> & source'
        guide['tools'][0]['name'] = '<img src=x onerror=alert(1)>'
        guide['start'] = {'where': '<script>ici</script>', 'access': 'Compte & documents'}
        guide['extension'] = '<img src=x> & suite'
        guide['extension_title'] = '<b>Planifier</b> & vérifier'
        item = {**self.item, 'guide': guide}
        resources.validate(self.data(item), ROOT)
        html = resources.render_resource(item, lambda path: path)
        self.assertNotIn('<script>', html)
        self.assertNotIn('<img', html)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt; &amp; source', html)
        self.assertIn('Ouvrir le guide', html)
        self.assertIn('<ol class="guide-steps">', html)
        self.assertIn('&lt;script&gt;ici&lt;/script&gt;', html)
        self.assertIn('&lt;img src=x&gt; &amp; suite', html)
        self.assertIn('&lt;b&gt;Planifier&lt;/b&gt; &amp; vérifier', html)
        doc = Document(html)
        self.assertTrue(set(doc.references) <= set(doc.ids))
        self.assertTrue(all(href[1:] in doc.ids for href in doc.links if href.startswith('#') and href != '#choisir-usage'))

    def test_astuce_is_escaped_and_opens_without_javascript(self):
        item = {'slug': 'conseil', 'published': True, 'kind': 'astuce', 'icon': 'mic',
                'title': 'Dicter', 'summary': 'Un conseil bref',
                'try_it': 'Explique <script>ce besoin</script> & précise les contraintes',
                'links': [{'label': 'Aide <officielle>', 'url': 'https://example.com/?a=1&b=2'}]}
        resources.validate(self.data(item), ROOT)
        html = resources.render_resource(item, lambda path: path)
        self.assertIn('<details>', html)
        self.assertIn('<summary id="resource-conseil-title">', html)
        self.assertNotIn('<script>', html)
        self.assertIn('&lt;script&gt;ce besoin&lt;/script&gt; &amp;', html)
        self.assertIn('aria-hidden="true"', html)
        self.assertIn('Aide &lt;officielle&gt;', html)
        self.assertIn('href="https://example.com/?a=1&amp;b=2"', html)
        for invalid in ({**item, 'try_it': ''}, {**item, 'prompts': self.item['prompts']},
                        {**item, 'guide': self.guide()},
                        {**item, 'links': [{'label': 'Lien', 'url': 'javascript:alert(1)'}]}):
            with self.assertRaises(ValueError):
                resources.validate(self.data(invalid), ROOT)

    def test_editorial_release_and_text_only_catalog(self):
        data = json.loads((ROOT / 'content/resources.json').read_text())
        _, published = resources.validate(data, ROOT)
        usages = [item for item in published if item['kind'] == 'usage']
        astuces = [item for item in published if item['kind'] == 'astuce']
        self.assertEqual((len(usages), len(astuces)), (10, 7))
        self.assertTrue(all(len(item['prompts']) == 1 and len(item['tips']) == 1 for item in usages))
        self.assertTrue(all(item['guide']['steps'] and item['guide']['checks'] for item in usages))
        self.assertTrue(all(item['short_title'] and item['guide']['start']['where']
                            and item['guide']['start']['access'] for item in usages))
        page = build.build()['ressources/index.html']
        doc = Document(page)
        self.assertEqual(doc.prompts, [])
        outputs = build.build()
        for item in usages:
            guide = outputs[resources.path(item).lstrip('/') + 'index.html']
            guide_doc = Document(guide)
            self.assertIn('Commencer simplement', guide)
            self.assertIn('id="resource-' + item['slug'] + '-first-step"', guide)
            if item.get('cover'):
                self.assertLess(guide.index('Copier le prompt'), guide.index('Pour démarrer'))
                self.assertIn('Découvrir la méthode', guide)
                self.assertIn(item['cover']['closing'], guide)
                self.assertIn(item['guide']['start']['access'], guide)
                self.assertIn(item['cover']['src'], guide)
                self.assertIn(item['cover']['small'], guide)
                self.assertEqual(guide.count('data-copy="resource-' + item['slug'] + '-prompt-1-text"'), 2)
                for step in item['guide']['steps']:
                    self.assertIn(escape(step['title']), guide)
                    self.assertIn(escape(step['text']), guide)
            else:
                self.assertLess(guide.index('Pour démarrer'), guide.index('Copier le prompt'))
                self.assertNotIn('guide-illustre.css', guide)
                if item.get('case_result'):
                    self.assertIn('Dans mon expérience :', guide)
                if item.get('caution'):
                    self.assertIn('À savoir :', guide)
            self.assertEqual(guide_doc.prompts, [prompt['text'] for prompt in item['prompts']])
            self.assertIn('<ol class="guide-steps">', guide)
            self.assertNotIn('<details class="resource-details">', guide)
            self.assertEqual(doc.links.count(resources.path(item)), 1)
            self.assertIn(item['catalog_title'], page)
            self.assertIn(item['catalog_outcome'], page)
            self.assertIn(resources.public_url(item), outputs['sitemap.xml'])
            self.assertIn(resources.public_url(item), outputs['llms-full.txt'])
        self.assertEqual(len([tag for tag, _ in doc.tags if tag == 'article']), 17)
        self.assertEqual(page.count('class="resource-card-link"'), 10)
        self.assertEqual(page.count('class="resource-card-action"'), 10)
        self.assertIn('10 guides', page)
        self.assertIn('7 astuces', page)
        self.assertNotIn('resources-index', page)
        self.assertEqual(len([tag for tag, attrs in doc.tags if tag == 'svg' and attrs.get('class') == 'resource-icon']), 17)
        self.assertTrue(all(attrs.get('aria-hidden') == 'true' and attrs.get('focusable') == 'false'
                            for tag, attrs in doc.tags if tag == 'svg'))
        self.assertFalse(any(tag in ('img', 'video', 'audio', 'iframe') for tag, _ in doc.tags))
        self.assertEqual(page.count('<details>'), len(astuces))
        self.assertEqual(page.count('class="resource-try-copy"'), len(astuces))
        self.assertLess(page.rindex('class="resource-card-link"'), page.index('<details>'))
        for topic, _ in resources.USAGE_TOPICS:
            self.assertIn(topic, doc.ids)
            self.assertIn(topic + '-title', doc.ids)
        self.assertEqual(len([id for id in doc.ids if id in {'resource-' + item['slug'] for item in published}]), 17)
        self.assertIn('cas-usage', doc.ids)
        self.assertIn('#astuces', doc.links)
        self.assertIn('#cas-usage', doc.links)
        self.assertIn('usage-index-title', doc.ids)
        self.assertFalse(any(tag == 'details' and attrs.get('id') == 'choisir-usage' for tag, attrs in doc.tags))
        for internal in ('État interne', 'Résultat final visé', 'Précision interne', 'Mission pour Work'):
            self.assertNotIn(internal, page)

    def test_illustrated_guides_preserve_instructions_links_and_cautions(self):
        data = json.loads((ROOT / 'content/resources.json').read_text(encoding='utf-8'))
        _, published = resources.validate(data, ROOT)
        guides = resources.ordered_usages(published)
        outputs = build.build()
        self.assertEqual(len({item['cover']['src'] for item in guides}), len(guides))
        for index, item in enumerate(guides, 1):
            with self.subTest(guide=item['slug']):
                page = outputs[resources.path(item).lstrip('/') + 'index.html']
                guide = item['guide']
                doc = Document(page)
                self.assertIn(f'Guide {index:02} / {len(guides):02}', page)
                self.assertIn(escape(item['cover']['checks_title']), page)
                self.assertIn(escape(item['tips'][0]), page)
                self.assertIn(escape(item['quick_start']), page)
                for check in guide['checks']:
                    self.assertIn(escape(check), page)
                if 'extension' in guide:
                    self.assertIn(escape(guide['extension']), page)
                else:
                    self.assertIn('<summary>Mon conseil</summary>', page)
                    self.assertNotIn('<p></p>', page)
                if item.get('caution') and not item['cover'].get('access_first'):
                    self.assertIn(escape(item['caution']), page)
                for link in guide['tools'] + item.get('links', []):
                    if 'url' in link:
                        self.assertIn(link['url'], doc.links)
                self.assertIn(resources.path(guides[index % len(guides)]), doc.links)

    def test_navigation_only_lists_published_sections_and_cards_escape_text(self):
        item = {**self.item, 'catalog_title': 'Lire <ici>', 'catalog_outcome': 'A & B'}
        self.assertEqual(resources.catalog_nav([]), '')
        nav = resources.catalog_nav([item])
        self.assertIn('1 guide<', nav)
        self.assertNotIn('#astuces', nav)
        page = resources.render_collection([item], lambda path: path)
        self.assertIn('Lire &lt;ici&gt;', page)
        self.assertIn('A &amp; B', page)
        self.assertNotIn('id="astuces"', page)
        self.assertNotIn('#cas-usage', resources.catalog_nav([{'kind': 'astuce'}]))

    def test_old_deep_links_reach_the_exact_guide_content(self):
        outputs = build.build()
        catalog = outputs['ressources/index.html']
        doc = Document(catalog)
        mapping = json.loads(re.search(r'<script type="application/json" id="resource-guide-links">(.*?)</script>', catalog).group(1))
        _, published = resources.validate(json.loads((ROOT / 'content/resources.json').read_text()), ROOT)
        for item in published:
            if item['kind'] != 'usage':
                continue
            previous = Document(resources.render_resource(item, lambda value: value))
            guide = Document(outputs[resources.path(item).lstrip('/') + 'index.html'])
            for anchor in previous.ids:
                with self.subTest(anchor=anchor):
                    self.assertIn(anchor, doc.ids)
                    if anchor != 'resource-' + item['slug']:
                        self.assertEqual(mapping[anchor], resources.path(item) + '#' + anchor)
                        self.assertIn(anchor, guide.ids)

    def test_publication_controls_indexing_and_machine_readable_content(self):
        # Le générateur réel travaille sur une source temporaire, jamais sur le contenu publié.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('templates', 'assets'):
                shutil.copytree(ROOT / name, root / name)
            (root / 'content').mkdir()
            shutil.copytree(ROOT / 'content/articles', root / 'content/articles')
            (root / 'content/editions.json').write_bytes((ROOT / 'content/editions.json').read_bytes())
            source = root / 'content/resources.json'
            with patch.object(build, 'ROOT', root):
                source.write_text(json.dumps(self.data()), encoding='utf-8')
                empty = build.build()
                self.assertIn('content="noindex, follow"', empty['ressources/index.html'])
                self.assertNotIn(resources.RESOURCE_URL, empty['sitemap.xml'])
                self.assertNotIn('resources-catalog.js', empty['ressources/index.html'])
                self.assertFalse(any(name.startswith('ressources/') and name != 'ressources/index.html' for name in empty))
                self.assertNotIn('http-equiv="refresh"', empty['ressources/index.html'])
                self.assertNotIn('home-resources-title', empty['index.html'])
                source.write_text(json.dumps(self.data(self.item)), encoding='utf-8')
                populated = build.build()
                page = populated['ressources/index.html']
                self.assertIn('content="index, follow, max-image-preview:large"', page)
                self.assertIn(resources.RESOURCE_URL, populated['sitemap.xml'])
                self.assertIn('/ressources/exemple/', populated['llms-full.txt'])
                self.assertIn('resources-catalog.js', page)
                self.assertIn('ressources/exemple/index.html', populated)
                self.assertIn('home-resources-title', populated['index.html'])
                self.assertNotIn('Les premières ressources', page)
                self.assertIn('"numberOfItems": 1', page)
                self.assertIn('"@type": "CreativeWork"', page)
                doc = Document(page)
                self.assertEqual(len(doc.ids), len(set(doc.ids)))
                self.assertTrue(set(doc.references) <= set(doc.ids))

    def test_journal_header_and_section_titles_stay_aligned(self):
        outputs = build.build()
        reference = outputs['articles/index.html'].split('<header ', 1)[1].split('</header>', 1)[0]
        self.assertIn('editorial-header', reference)
        self.assertIn('class="journal-name"', reference)
        for path in ('index.html', 'articles/index.html', 'ressources/index.html'):
            with self.subTest(page=path):
                header = outputs[path].split('<header ', 1)[1].split('</header>', 1)[0]
                self.assertEqual(header.replace(' aria-current="page"', ''),
                                 reference.replace(' aria-current="page"', ''))
                active = [attrs['href'] for tag, attrs in Document(outputs[path]).tags
                          if tag == 'a' and attrs.get('aria-current') == 'page']
                if path == 'index.html':
                    self.assertEqual(active, [])
                else:
                    self.assertEqual(set(active), {'/' + path.removesuffix('index.html')})
                    self.assertIn('class="listing-heading ', outputs[path])

    def test_navigation_and_accessibility_references(self):
        outputs = build.build()
        documents = {path: Document(html) for path, html in outputs.items()
                     if path in ('index.html', '404.html') or path.startswith(('articles/', 'ressources/'))}
        for path, doc in documents.items():
            with self.subTest(page=path):
                self.assertEqual(doc.headings.count('h1'), 1)
                self.assertEqual(len(doc.ids), len(set(doc.ids)))
                self.assertTrue(set(doc.references) <= set(doc.ids))
                self.assertIn('/ressources/', doc.links)
                self.assertIn('/articles/', doc.links)
                for href in doc.links:
                    if href.startswith('/#'):
                        self.assertIn(href[2:], documents['index.html'].ids)
                    elif href.startswith('#'):
                        self.assertIn(href[1:], doc.ids)
                    elif href.startswith(('/articles/', '/ressources/')):
                        target, _, anchor = href.partition('#')
                        target_path = target.lstrip('/') + 'index.html'
                        self.assertIn(target_path, documents)
                        if anchor:
                            self.assertIn(anchor, documents[target_path].ids)


if __name__ == '__main__':
    unittest.main()
