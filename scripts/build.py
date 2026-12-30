#!/usr/bin/env python3
"""Génère le site statique à partir de content/, sans dépendance."""
import argparse
from datetime import date
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
from string import Template
import sys
from urllib.parse import urlsplit
import resources
import articles

ROOT = Path(__file__).resolve().parents[1]
MONTHS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet',
          'août', 'septembre', 'octobre', 'novembre', 'décembre')
ARROW = '<span class="arrow" aria-hidden="true">↗</span>'
INTERNAL_ARROW = '<span class="arrow" aria-hidden="true">→</span>'
LEGACY = ('outils-ia', 'outils-ia/maturite-ia', 'outils-ia/cas-usage',
          'outils-ia/roi-ia', 'outils-ia/registre-ia', 'contact')
REDIRECTS = {**{path: '/' for path in LEGACY}, 'outils-ia': '/ressources/',
             'outils-ia/cas-usage': '/ressources/', 'blog': '/articles/'}
AUTHOR_ID = articles.SITE_URL + '/#author'
WEBSITE_ID = articles.SITE_URL + '/#website'
ABOUT_URL = articles.SITE_URL + '/a-propos/'
ABOUT_UPDATED = date(2026, 12, 30)
PODCASTS = {
    'spotify': ('Spotify', 'https://open.spotify.com/show/0psMYwaLxfeGUb0gXLTlyd'),
    'applepodcasts': ('Apple Podcasts', 'https://podcasts.apple.com/fr/podcast/le-passage-ia/id6853693508'),
    'deezer': ('Deezer', 'https://www.deezer.com/fr/show/1003944451'),
}


def linkedin_url(value):
    parsed = urlsplit(value)
    if parsed.scheme != 'https' or parsed.hostname not in ('www.linkedin.com', 'fr.linkedin.com', 'linkedin.com'):
        raise ValueError(f'Adresse LinkedIn HTTPS attendue : {value}')
    return value


def asset(path):
    if not path.startswith(('/assets/passage/', '/assets/resources/')) or '..' in Path(path).parts:
        raise ValueError(f'Chemin d’image invalide : {path}')
    file = ROOT / path.lstrip('/')
    if not file.is_file():
        raise ValueError(f'Ressource absente : {path}')
    return path + '?v=' + sha256(file.read_bytes()).hexdigest()[:10]


def date_label(value):
    d = date.fromisoformat(value)
    return f'{d.day} {MONTHS[d.month - 1]} {d.year}'


def podcast_links(episode=None, *, icons=False):
    """Les lecteurs sans épisode distribué proposent les pages de l’émission."""
    if episode is not None and (not isinstance(episode, dict) or episode.keys() - PODCASTS.keys()):
        raise ValueError('Plateforme de podcast inconnue')
    sprite = asset('/assets/passage/podcasts.svg') if icons else None
    links = []
    for key, (name, show_url) in PODCASTS.items():
        if episode and key not in episode:
            continue
        url = episode[key] if episode else show_url
        if not isinstance(url, str) or not url.startswith('https://' + urlsplit(show_url).netloc + '/'):
            raise ValueError('Adresse de podcast invalide pour ' + name)
        label = f'Le Passage IA sur {name}'
        attrs = f'aria-label="{label}" title="{label}" ' if icons else ''
        content = (f'<svg aria-hidden="true" focusable="false" width="22" height="22" fill="currentColor">'
                   f'<use href="{sprite}#{key}"/></svg>') if icons else name
        links.append(f'<a href="{escape(url)}" {attrs}target="_blank" rel="noopener noreferrer" '
                     f'aria-describedby="podcast-note">{content}</a>')
    return ''.join(links)


def article_audio(edition):
    """Un MP3 portant le nom de l'article active le lecteur sur cette seule page."""
    slug = edition['slug']
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug):
        raise ValueError('Identifiant audio invalide')
    url = f'/assets/passage/audio/{slug}.mp3'
    path = ROOT / url.lstrip('/')
    if not path.exists():
        return ''
    if not path.is_file() or path.is_symlink() or path.stat().st_size == 0:
        raise ValueError('Fichier audio invalide : ' + slug)
    src = asset(url)
    waveform = path.with_suffix('.json')
    duration, peaks = 0, []
    if waveform.is_file():
        info = json.loads(waveform.read_text(encoding='utf-8'))
        if not isinstance(info, dict) or info.get('version') != src.split('?v=')[1]:
            raise ValueError('Empreinte audio à actualiser : ' + slug)
        duration, peaks = info.get('duration'), info.get('peaks')
        if (type(duration) not in (int, float) or not 0 < duration < 86400
                or not isinstance(peaks, list) or not 1 <= len(peaks) <= 2000
                or any(type(n) is not int or not 0 <= n <= 100 for n in peaks)):
            raise ValueError('Forme d’onde invalide : ' + slug)
    minutes, seconds = divmod(round(duration), 60)
    template = Template((ROOT / 'templates/article-audio.html').read_text(encoding='utf-8'))
    episode = edition.get('podcast_links')
    return '\n' + template.substitute(
        podcast_label='Écouter aussi sur' if episode else 'Retrouver le podcast sur',
        podcast_links=podcast_links(episode),
        title=escape(edition.get('audio_title', edition['title'])), src=escape(src), duration=duration,
        stamp=f'{minutes} min {seconds} s' if duration else '',
        peaks=','.join(map(str, peaks)), preload='none' if duration else 'metadata').rstrip()


def image_tag(edition, featured=False, article=False):
    image = edition['image']
    for key in ('width', 'height'):
        if not isinstance(image[key], int) or image[key] <= 0:
            raise ValueError(f'Dimension invalide : {edition["slug"]}')
    attrs = f'src="{escape(asset(image["src"]))}" width="{image["width"]}" height="{image["height"]}" alt="{escape(edition["alt"])}" decoding="async"'
    if image.get('srcset'):
        sources = []
        for source in image['srcset'].split(','):
            path, width = source.strip().split()
            if not re.fullmatch(r'\d+w', width):
                raise ValueError('Descripteur srcset invalide')
            sources.append(asset(path) + ' ' + width)
        if article:
            sizes = '(max-width: 480px) calc(100vw - 36px), (max-width: 760px) min(44rem, calc(100vw - 40px)), 44rem'
        elif featured:
            sizes = '(max-width: 480px) calc(100vw - 36px), (max-width: 760px) calc(100vw - 40px), (max-width: 900px) calc(100vw - 64px), (max-width: 1100px) calc((100vw - 64px) * 5 / 9), min(768px, calc((100vw - 112px) * .6))'
        else:
            sizes = '(max-width: 480px) calc(100vw - 36px), (max-width: 640px) calc(100vw - 40px), (max-width: 760px) calc((100vw - 60px) / 2), (max-width: 1100px) calc((100vw - 88px) / 2), min(407px, calc((100vw - 172px) / 3))'
        attrs += f' srcset="{escape(", ".join(sources))}" sizes="{sizes}"'
    if featured:
        attrs += ' fetchpriority="high"'
    else:
        attrs += ' loading="lazy"'
    return f'<img {attrs}>'


def link(url, text, classes='text-link'):
    return f'<a class="{classes}" href="{escape(url)}" target="_blank" rel="noopener noreferrer" aria-describedby="external-note">{escape(text)} {ARROW}</a>'


def reading_link(minutes):
    return (f'<span>Lire l’article <span class="read-time">· {minutes} min</span></span> '
            f'{INTERNAL_ARROW}')


def render_feature(e, minutes):
    return f'''<article class="feature">
   <a class="feature-link" href="{articles.path(e)}" aria-labelledby="latest-title latest-read">
    <div class="feature-image">{image_tag(e, True)}</div>
    <div class="feature-copy"><p class="eyebrow">{escape(e['theme'])}</p><h2 id="latest-title">{escape(e['title'])}</h2><p>{escape(e['summary'])}</p><span class="text-link" id="latest-read">{reading_link(minutes)}</span></div>
   </a>
  </article>'''


def render_card(e, minutes, heading='h3'):
    prefix = 'edition-' + e['slug']
    return f'''<article class="edition" id="{prefix}">
  <a class="edition-link" href="{articles.path(e)}" aria-labelledby="{prefix}-title {prefix}-read">
   <div class="edition-image">{image_tag(e)}</div>
   <div class="edition-meta"><span>{escape(e['theme'])}</span><time datetime="{e['date']}">{date_label(e['date'])}</time></div>
   <{heading} id="{prefix}-title">{escape(e['title'])}</{heading}>
   <p>{escape(e['summary'])}</p>
   <span class="read-link" id="{prefix}-read">{reading_link(minutes)}</span>
  </a>
 </article>'''


def guide_teaser(item, heading_id):
    cover = item.get('cover')
    image = (f'<img src="{escape(asset(cover["small"]))}" alt="" width="720" height="585" '
             'loading="lazy" decoding="async">') if cover else ''
    title = escape(item.get('catalog_title', item['title']))
    outcome = escape(item.get('catalog_outcome', item['summary']))
    return f'''<a class="guide-teaser" href="{resources.path(item)}">
   {image}
   <div><span class="eyebrow">En pratique</span>
    <h2 id="{heading_id}">{title} {INTERNAL_ARROW}</h2><p>{outcome}</p>
   </div>
  </a>'''


def render_resources_feature(usages):
    if not usages:
        return ''
    return f'''<section class="home-resources shell" aria-labelledby="home-resources-title">
  {guide_teaser(usages[0], 'home-resources-title')}
  <a class="text-link" href="/ressources/">Toutes les ressources {INTERNAL_ARROW}</a>
 </section>'''


def render_page(content, *, head, title, description, canonical, robots,
                author, newsletter, year, schema=None, scripts='', resource_page=False,
                article_section=None, edition=None, guide_back='', search_title=None):
    if schema is not None:
        graph = schema.get('@graph', [{key: value for key, value in schema.items() if key != '@context'}])
        for node in graph:
            if node.get('@type') in ('CollectionPage', 'WebPage'):
                node.setdefault('@id', canonical + '#page')
                node.setdefault('isPartOf', {'@id': WEBSITE_ID})
        graph += [
            {'@type': 'WebSite', '@id': WEBSITE_ID, 'url': articles.SITE_URL + '/',
             'name': 'Le Passage IA', 'inLanguage': 'fr-FR', 'publisher': {'@id': AUTHOR_ID}},
            {'@type': 'Person', '@id': AUTHOR_ID, 'name': author['name'], 'url': ABOUT_URL,
             'sameAs': [author['profile']]},
        ]
        schema = {'@context': 'https://schema.org', '@graph': graph}
    structured = '' if schema is None else '<script type="application/ld+json">' + json.dumps(schema, ensure_ascii=False).replace('<', '\\u003c') + '</script>'
    articles_current = ' aria-current="' + article_section + '"' if article_section else ''
    resources_current = ' aria-current="page"' if resource_page else ''
    editorial = not guide_back
    brand = ('<span class="journal-name">Le Passage <em>IA.</em></span>' if editorial
             else f'<span>{escape(author["name"])}</span>')
    brand_label = 'Le Passage IA, accueil' if editorial else escape(author['name']) + ', accueil du Passage IA'
    primary_links = guide_back or (f'<a href="/articles/"{articles_current}>Articles</a>\n'
                                  f'  <a href="/ressources/"{resources_current}>Ressources</a>')
    return Template((ROOT / 'templates/page.html').read_text(encoding='utf-8')).substitute(
        head=head, title=escape(title), description=escape(description),
        search_title=escape(search_title or title),
        about_current=' aria-current="page"' if canonical == ABOUT_URL else '',
        header_class=' editorial-header' if editorial else '', brand=brand, brand_label=brand_label,
        canonical=escape(canonical), robots=robots, structured_data=structured,
        scripts=scripts, content=content, author_name=escape(author['name']), year=year,
        resources_current=resources_current, articles_current=articles_current, primary_links=primary_links,
        og_type='article' if edition else 'website',
        share_image=escape(articles.SITE_URL + (edition['image']['src'] if edition else '/assets/passage/partage.jpg')),
        share_image_alt=escape(edition['alt'] if edition else 'Un passage entre l’histoire du travail et le monde numérique'),
        extra_meta=f'<meta property="article:published_time" content="{edition["date"]}">\n<meta property="article:modified_time" content="{edition["integrated"]}">\n<meta property="article:author" content="{escape(author["url"])}">' if edition else '',
        footer_subscribe=link(newsletter, 'S’abonner'), podcast_icons=podcast_links(icons=True))


def build():
    data = json.loads((ROOT / 'content/editions.json').read_text(encoding='utf-8'))
    updated = date.fromisoformat(data['updated'])
    resource_data = json.loads((ROOT / 'content/resources.json').read_text(encoding='utf-8'))
    resources_updated, published = resources.validate(resource_data, ROOT)
    site_updated = max(updated, resources_updated)
    newsletter = linkedin_url(data['newsletter_url'])
    profile = linkedin_url(data['author']['url'])
    author = {'@id': AUTHOR_ID, 'name': data['author']['name'], 'url': ABOUT_URL}
    editions = data['editions']
    if not editions:
        raise ValueError('Au moins un article est nécessaire')
    slugs = set()
    urls = set()
    for e in editions:
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', e['slug']) or e['slug'] in slugs:
            raise ValueError('Identifiant d’article invalide ou dupliqué')
        slugs.add(e['slug'])
        if 'url' in e:
            linkedin_url(e['url'])
            if e['url'] in urls:
                raise ValueError('Adresse d’article dupliquée')
            urls.add(e['url'])
        if date.fromisoformat(e['date']) > updated:
            raise ValueError('La date updated doit inclure le dernier article')
        for field in ('title', 'theme', 'summary', 'alt'):
            if not isinstance(e[field], str) or not e[field].strip():
                raise ValueError(f'Champ {field} manquant dans {e["slug"]}')
        image_tag(e)
        if not date.fromisoformat(e['date']) <= date.fromisoformat(e['integrated']) <= updated:
            raise ValueError('Date d’intégration invalide : ' + e['slug'])
    editions = sorted(editions, key=lambda e: e['date'], reverse=True)
    internal_paths = {articles.path(e) for e in editions}
    bodies = {e['slug']: articles.load(e, ROOT, internal_paths) for e in editions}
    references = {e['slug']: articles.sources(e) for e in editions}
    visible = editions[:4]
    latest = visible[0]
    usages = resources.ordered_usages(published)
    guides_by_slug = {item['slug']: item for item in usages}
    by_slug = {e['slug']: e for e in editions}
    site_description = 'Comment l’intelligence artificielle change-t-elle nos métiers et notre quotidien ? Articles, podcasts et guides pratiques de Charles Berthou.'
    head = f'''<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#102f38">
<link rel="icon" type="image/svg+xml" href="/favicon.svg?v=passage-20261004">
<link rel="icon" type="image/png" href="/favicon.png?v=passage-20261004">
<link rel="preload" href="/assets/passage/libre-caslon-display.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{asset('/assets/passage/fonts.css')}">
<link rel="stylesheet" href="{asset('/assets/passage/site.css')}">'''
    schema = {
        '@context': 'https://schema.org', '@type': 'CollectionPage',
        'name': 'Le Passage IA | ' + author['name'], 'url': articles.SITE_URL + '/',
        'description': site_description,
        'inLanguage': 'fr-FR', 'author': {'@type': 'Person', **author},
        'mainEntity': {'@type': 'ItemList', 'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'item': {
                '@type': 'Article', 'headline': e['title'], 'url': articles.SITE_URL + articles.path(e),
                'datePublished': e['date'], 'author': {'@type': 'Person', **author}}}
            for i, e in enumerate(visible)]}}
    if published:
        schema['hasPart'] = {'@type': 'CollectionPage', 'name': 'Ressources', 'url': resources.RESOURCE_URL}
    content = Template((ROOT / 'templates/index.html').read_text(encoding='utf-8')).substitute(
        latest_date=latest['date'], latest_date_label=date_label(latest['date']),
        feature=render_feature(latest, bodies[latest['slug']]['minutes']),
        cards='\n'.join(render_card(e, bodies[e['slug']]['minutes']) for e in visible[1:]),
        all_editions=f'<a class="text-link" href="/articles/">Tous les articles {INTERNAL_ARROW}</a>',
        resources_feature=render_resources_feature(usages))
    common = dict(head=head, author={**author, 'profile': profile}, newsletter=newsletter, year=site_updated.year)
    about_text = Template((ROOT / 'templates/about.html').read_text(encoding='utf-8')).substitute(
        author_name=escape(author['name']), profile=link(profile, 'Charles Berthou sur LinkedIn'))
    about = render_page(about_text, **common, canonical=ABOUT_URL,
        title='À propos de Charles Berthou | Le Passage IA',
        description='Charles Berthou présente Le Passage IA, ses articles sur la transformation des métiers et ses expériences avec l’intelligence artificielle au quotidien.',
        robots='index, follow, max-image-preview:large',
        schema={'@type': 'ProfilePage', '@id': ABOUT_URL + '#page', 'url': ABOUT_URL,
                'name': 'À propos de Charles Berthou', 'inLanguage': 'fr-FR',
                'mainEntity': {'@id': AUTHOR_ID}, 'isPartOf': {'@id': WEBSITE_ID}})
    guide_common = {**common, 'head': head + f'\n<link rel="stylesheet" href="{asset("/assets/passage/resources-layout.css")}">'}
    catalog_common = {**common, 'head': head + f'\n<link rel="stylesheet" href="{asset("/assets/passage/resources-catalog.css")}">'}
    validation = '<meta name="msvalidate.01" content="E3AF9FF4F06C8C17588C493CBC889ED4">'
    home = {**common, 'head': head + '\n' + validation}
    page = render_page(content, **home,
        search_title='Le Passage IA | Articles et guides sur l’intelligence artificielle',
        title='Le Passage IA | ' + author['name'],
        description=site_description,
        canonical=articles.SITE_URL + '/', robots='index, follow, max-image-preview:large', schema=schema)
    resource_content = Template((ROOT / 'templates/resources.html').read_text(encoding='utf-8')).substitute(
        resources_nav=resources.catalog_nav(published),
        resources_content=resources.render_collection(published, asset))
    resource_page = render_page(resource_content, **catalog_common,
        search_title='Guides pratiques et prompts pour utiliser l’IA | Le Passage IA',
        title='Ressources IA : modes d’emploi et prompts | Le Passage IA',
        description=resources.RESOURCE_DESCRIPTION if published else 'Les ressources du Passage IA sont en préparation : usages personnels de l’IA, prompts et conseils de Charles Berthou.',
        canonical=resources.RESOURCE_URL,
        robots='index, follow, max-image-preview:large' if published else 'noindex, follow',
        schema=resources.structured_data(published, author), resource_page=True,
        scripts=f'<script src="{asset("/assets/passage/resources-catalog.js")}" defer></script>' if published else '')
    guide_pages = {}
    guide_template = Template((ROOT / 'templates/resource-guide.html').read_text(encoding='utf-8'))
    illustrated = Template((ROOT / 'templates/guide-illustre.html').read_text(encoding='utf-8').rstrip())
    for i, item in enumerate(usages):
        following = usages[(i + 1) % len(usages)]
        url = resources.public_url(item)
        modified = item.get('updated', resources_updated.isoformat())
        byline = (f'<p class="article-byline"><span>{escape(author["name"])}</span>'
                  f'<span>Mis à jour le <time datetime="{modified}">{date_label(modified)}</time></span></p>')
        back_link = (f'<a class="text-link article-back" href="/ressources/#resource-{item["slug"]}">'
                     '<span aria-hidden="true">←</span> Toutes les ressources</a>')
        if item.get('cover'):
            body = resources.render_illustrated(item, asset, illustrated, byline, i + 1, len(usages))
            layout = {**common, 'head': head + f'\n<link rel="stylesheet" href="{asset("/assets/passage/guide-illustre.css")}">',
                      'guide_back': back_link}
        else:
            body = back_link + '\n ' + resources.render_resource(item, asset, standalone=True, byline=byline)
            layout = guide_common
        reading = ''
        if item.get('related_article'):
            related_article = by_slug[item['related_article']]
            reading = ('<aside class="guide-reading"><p class="eyebrow">À lire aussi</p>'
                       f'<a href="{articles.path(related_article)}">{escape(related_article["title"])} {INTERNAL_ARROW}</a></aside>')
        guide_content = guide_template.substitute(reading=reading,
            slug=item['slug'], guide_content=body,
            next_url=resources.path(following), next_title=escape(following.get('short_title', following['title'])))
        guide_schema = {'@context': 'https://schema.org', '@graph': [
            {'@type': 'CreativeWork', '@id': url + '#guide', 'url': url,
             'name': item['title'], 'description': item['summary'],
             'inLanguage': 'fr-FR', 'author': {'@type': 'Person', **author},
             'dateModified': modified, 'mainEntityOfPage': url,
             'isPartOf': {'@type': 'CollectionPage', 'url': resources.RESOURCE_URL, 'name': 'Ressources'}},
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': 'Accueil', 'item': articles.SITE_URL + '/'},
                {'@type': 'ListItem', 'position': 2, 'name': 'Ressources', 'item': resources.RESOURCE_URL},
                {'@type': 'ListItem', 'position': 3, 'name': item['title'], 'item': url}]}]}
        guide_node = guide_schema['@graph'][0]
        guide_node.update(genre='Guide pratique', isAccessibleForFree=True)
        if item.get('cover'):
            guide_node.update(image=articles.SITE_URL + item['cover']['src'], name=item['catalog_title'])
        if item.get('faq'):
            guide_node['hasPart'] = [
                {'@type': 'Question', '@id': url + f'#question-{n}', 'name': qa['question'],
                 'acceptedAnswer': {'@type': 'Answer', 'text': qa['answer']}}
                for n, qa in enumerate(item['faq'], 1)]
        if item.get('related_article'):
            guide_node['mentions'] = {'@id': articles.SITE_URL + articles.path(related_article) + '#article'}
        guide_pages[resources.path(item).lstrip('/') + 'index.html'] = render_page(
            guide_content, **layout, title=(item['catalog_title'] if item.get('cover') else item['title']) + ' | Le Passage IA',
            search_title=item.get('meta_title'), description=item.get('meta_description', item['summary']), canonical=url,
            robots='index, follow, max-image-preview:large', schema=guide_schema, resource_page=True,
            scripts=f'<script src="{asset("/assets/passage/resources.js")}" defer></script>')
    archive_description = 'Travail, santé, environnement et vie quotidienne. Lisez les articles de Charles Berthou sur l’IA et retrouvez les épisodes disponibles en podcast.'
    archive_schema = {
        '@context': 'https://schema.org', '@type': 'CollectionPage',
        'name': 'Articles | Le Passage IA', 'url': articles.ARCHIVE_URL,
        'description': archive_description, 'inLanguage': 'fr-FR',
        'author': {'@type': 'Person', **author},
        'mainEntity': {'@type': 'ItemList', 'numberOfItems': len(editions), 'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'name': e['title'],
             'url': articles.SITE_URL + articles.path(e)} for i, e in enumerate(editions)]}}
    archive_content = Template((ROOT / 'templates/articles.html').read_text(encoding='utf-8')).substitute(
        cards='\n'.join(render_card(e, bodies[e['slug']]['minutes'], 'h2') for e in editions))
    archive_page = render_page(archive_content, **common, title='Articles | Le Passage IA',
        search_title='Articles sur l’IA, le travail et la société | Le Passage IA',
        description=archive_description, canonical=articles.ARCHIVE_URL,
        robots='index, follow, max-image-preview:large', schema=archive_schema, article_section='page')
    article_pages = {}
    article_template = Template((ROOT / 'templates/article.html').read_text(encoding='utf-8'))
    for i, e in enumerate(editions):
        body = bodies[e['slug']]
        url = articles.SITE_URL + articles.path(e)
        next_edition = editions[(i + 1) % len(editions)]
        related = guides_by_slug.get(e.get('related_guide'))
        update_note = ''
        if e['integrated'] != e['date']:
            update_note = (f'<span>Mis à jour le <time datetime="{e["integrated"]}">'
                           f'{date_label(e["integrated"])}</time></span>')
        player = article_audio(e)
        article_common = common
        if player:
            article_common = {
                **common,
                'head': head + f'\n<link rel="stylesheet" href="{asset("/assets/passage/article-audio.css")}">',
                'scripts': f'<script src="{asset("/assets/passage/article-audio.js")}" defer></script>',
            }
        source_footer = ''
        if 'url' in e:
            source_link = link(e['url'], 'Publication d’origine sur LinkedIn')
            source_footer = f'\n  <footer class="article-source">{source_link}</footer>'
        lead = escape(e['summary'])
        if e.get('italic_lead') is True:
            lead = f'<em>{lead}</em>'
        article_content = article_template.substitute(
            audio_player=player,
            theme=escape(e['theme']), article_title=escape(e['title']), author_name=escape(author['name']),
            date=e['date'], date_label=date_label(e['date']), minutes=body['minutes'],
            update_note=update_note, archive_link='/articles/#edition-' + e['slug'],
            related_guide='  ' + guide_teaser(related, 'related-guide-title') if related else '',
            summary=lead, image=image_tag(e, True, article=True), body=body['html'],
            references=references[e['slug']]['html'],
            source_footer=source_footer,
            next_url=articles.path(next_edition), next_title=escape(next_edition['title']))
        article_schema = {'@context': 'https://schema.org', '@graph': [
            {'@type': 'Article', '@id': url + '#article', 'url': url, 'mainEntityOfPage': url,
             'headline': e['title'], 'description': e['summary'], 'datePublished': e['date'],
             'dateModified': e['integrated'],
             'author': {'@type': 'Person', **author}, 'inLanguage': 'fr-FR',
             'image': articles.SITE_URL + e['image']['src'], 'wordCount': body['words'],
             **({'sameAs': e['url']} if 'url' in e else {}),
             'isPartOf': {'@type': 'CollectionPage', 'url': articles.ARCHIVE_URL, 'name': 'Le Passage IA'}},
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': 'Accueil', 'item': articles.SITE_URL + '/'},
                {'@type': 'ListItem', 'position': 2, 'name': 'Articles', 'item': articles.ARCHIVE_URL},
                {'@type': 'ListItem', 'position': 3, 'name': e['title'], 'item': url}]}]}
        article = article_schema['@graph'][0]
        article.update(articleSection=e['theme'], publisher={'@id': AUTHOR_ID},
                       isAccessibleForFree=True, timeRequired=f'PT{body["minutes"]}M')
        if related:
            article['mentions'] = {'@id': resources.public_url(related) + '#guide'}
        if e.get('sources'):
            article['citation'] = [{'@type': 'CreativeWork', 'url': ref['url'], 'name': ref['title']}
                                   for ref in e['sources']]
        if player:
            article['audio'] = {
                '@id': url + '#audio',
                '@type': 'AudioObject', 'name': e.get('audio_title', e['title']),
                'contentUrl': articles.SITE_URL + asset(f'/assets/passage/audio/{e["slug"]}.mp3'),
                'encodingFormat': 'audio/mpeg', 'inLanguage': 'fr-FR'}
            wave = ROOT / 'assets/passage/audio' / (e['slug'] + '.json')
            if wave.exists():
                duration = json.loads(wave.read_text(encoding='utf-8'))['duration']
                article['audio']['duration'] = f'PT{round(duration)}S'
            if e.get('podcast_links'):
                episode = {'@type': 'PodcastEpisode', '@id': url + '#episode', 'url': url,
                           'name': e['title'], 'inLanguage': 'fr-FR', 'author': {'@id': AUTHOR_ID},
                           'associatedMedia': {'@id': url + '#audio'}, 'isBasedOn': {'@id': article['@id']},
                           'sameAs': list(e['podcast_links'].values()),
                           'partOfSeries': {'@type': 'PodcastSeries', '@id': articles.SITE_URL + '/#podcast',
                                            'name': 'Le Passage IA', 'sameAs': [u for _, u in PODCASTS.values()]}}
                article_schema['@graph'].append(episode)
        article_pages[articles.path(e).lstrip('/') + 'index.html'] = render_page(article_content, **article_common,
            title=e['title'] + ' | Le Passage IA', search_title=e.get('meta_title'),
            description=e.get('meta_description', e['summary']), canonical=url,
            robots='index, follow, max-image-preview:large', schema=article_schema,
            article_section='location', edition=e)
    sitemap_entries = [(articles.SITE_URL + '/', site_updated), (articles.ARCHIVE_URL, updated)]
    sitemap_entries += [(articles.SITE_URL + articles.path(e), date.fromisoformat(e['integrated'])) for e in editions]
    if published:
        catalog_updated = date.fromisoformat(resource_data.get('catalog_updated', resource_data['updated']))
        sitemap_entries.append((resources.RESOURCE_URL, max(catalog_updated, resources_updated)))
        sitemap_entries += [(resources.public_url(item), date.fromisoformat(item['updated']) if 'updated' in item else resources_updated)
                            for item in usages]
    sitemap_entries.append((ABOUT_URL, ABOUT_UPDATED))
    llms = f'''# Le Passage IA

> Les articles et les usages de l’IA de {author['name']}, sur le travail, les organisations, la société et le quotidien.

Les articles complets du Passage IA sont lisibles sur ce site. L’abonnement à la newsletter est proposé sur LinkedIn.

- [Tous les articles]({articles.ARCHIVE_URL})
- [Newsletter Le Passage IA]({newsletter})
- [À propos de {author['name']}]({ABOUT_URL})
- [{author['name']} sur LinkedIn]({profile})

## Articles

'''
    llms += '\n'.join(f'- [{e["title"]}]({articles.SITE_URL + articles.path(e)})' for e in editions) + '\n'
    if published:
        llms += f'\n## Ressources\n\nDes modes d’emploi, outils, étapes et prompts issus de mes usages personnels de l’IA : [Ressources]({resources.RESOURCE_URL})\n'
    if published:
        llms += '\n' + '\n'.join(f'- [{item["title"]}]({resources.public_url(item)})' for item in usages) + '\n'
    llms += '\n## Texte intégral\n\n- [Articles, guides et prompts](' + articles.SITE_URL + '/llms-full.txt)\n'
    resources_full = ('\n## Ressources\n\nAuteur : ' + author['name'] + '\nMise à jour : '
                      + resources_updated.isoformat() + '\n\n' + '\n\n'.join(resources.render_text(item) for item in published) + '\n') if published else ''
    outputs = {
        'index.html': page,
        'a-propos/index.html': about,
        'articles/index.html': archive_page,
        **article_pages,
        'ressources/index.html': resource_page,
        **guide_pages,
        'llms.txt': llms,
        'llms-full.txt': llms + '\n## Articles\n\n' + '\n\n'.join(
            f'### {e["title"]}\n\nAuteur : {author["name"]}\nDate de publication : {e["date"]}\nMise à jour : {e["integrated"]}\nArticle : {articles.SITE_URL + articles.path(e)}'
            + (f'\nPublication LinkedIn : {e["url"]}' if 'url' in e else '')
            + f'\n\n{bodies[e["slug"]]["text"]}{references[e["slug"]]["text"]}'
            for e in editions) + '\n' + resources_full,
        'sitemap.xml': '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + '\n'.join(f'  <url><loc>{url}</loc><lastmod>{modified.isoformat()}</lastmod></url>' for url, modified in sitemap_entries) + '\n</urlset>\n',
        '404.html': render_page('<main id="contenu" class="return-page shell" tabindex="-1"><p class="eyebrow">Le Passage IA · 404</p><h1>Le chemin a changé.</h1><p>Cette page n’est plus disponible. Retrouvez les articles et les ressources du Passage IA.</p><a class="button" href="/">Revenir à l’accueil <span aria-hidden="true">→</span></a></main>', **common,
            title='Page introuvable | Le Passage IA', description='Retrouvez les articles et les ressources du Passage IA.',
            canonical=articles.SITE_URL + '/404.html', robots='noindex, follow'),
    }
    for path, target in REDIRECTS.items():
        label = 'Retrouver les ressources' if target == '/ressources/' else 'Retrouver les articles' if target == '/articles/' else 'Revenir à l’accueil'
        redirect = f'<!doctype html><html lang="fr"><head>{head}<title>Page déplacée | Le Passage IA</title><meta name="robots" content="noindex, follow"><link rel="canonical" href="{articles.SITE_URL}{target}"><meta http-equiv="refresh" content="0; url={target}"></head><body><main class="return-page shell"><p class="eyebrow">Le Passage IA</p><h1>Le chemin a changé.</h1><p><a class="text-link" href="{target}">{label} <span aria-hidden="true">→</span></a></p></main></body></html>\n'
        outputs[path + '/index.html'] = redirect
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Vérifie les pages sans les modifier')
    args = parser.parse_args()
    try:
        outputs = build()
        outdated = []
        for name, content in outputs.items():
            path = ROOT / name
            if args.check:
                if not path.is_file() or path.read_text(encoding='utf-8') != content:
                    outdated.append(name)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding='utf-8')
        if outdated:
            print('À régénérer avec python3 scripts/build.py : ' + ', '.join(outdated), file=sys.stderr)
            return 1
        print(f'{len(outputs)} fichiers vérifiés' if args.check else f'{len(outputs)} fichiers générés')
        return 0
    except (ValueError, KeyError, OSError) as exc:
        print(f'Génération impossible : {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
