"""Validation et HTML des ressources, en amélioration progressive et sans dépendance."""
from datetime import date
from html import escape
from pathlib import Path, PurePosixPath
import json
import re
from urllib.parse import unquote, urlsplit
from resource_icons import ICONS, render_icon
from site_config import SITE_URL

RESOURCE_URL = SITE_URL + '/ressources/'
RESOURCE_DESCRIPTION = 'Préparer les menus, écrire un livre ou créer une application avec l’IA. Retrouvez les étapes, les précautions et les prompts de chaque guide.'
USAGE_TOPICS = (
    ('quotidien', 'Simplifier ses tâches et démarches'),
    ('creation', 'Créer des contenus et des outils'),
    ('decisions', 'Mieux comprendre et décider'),
)
EMPTY_STATE = '''<section class="resources-empty" aria-labelledby="resources-empty-title">
   <p class="eyebrow">Prochainement</p>
   <h2 id="resources-empty-title">Les premières ressources<br>sont en préparation.</h2>
   <p>Je partagerai ici mes expériences, accompagnées des prompts et des conseils pour les reproduire.</p>
   <a class="text-link" href="/#editions">Découvrir les articles <span class="arrow" aria-hidden="true">→</span></a>
  </section>'''


def text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'Texte de ressource manquant ou invalide : {field}')
    return value


def items(value, field):
    if not isinstance(value, list):
        raise ValueError(f'Liste attendue : {field}')
    return value


def resource_url(value, root):
    """Accepte HTTPS ou un document local existant, jamais une URL exécutable."""
    text(value, 'url')
    parsed = urlsplit(value)
    if any(char.isspace() or ord(char) < 32 for char in value):
        raise ValueError('L’adresse de ressource contient un espace ou caractère de contrôle')
    if parsed.scheme == 'https' and parsed.hostname and not parsed.username and not parsed.password:
        return value
    path = PurePosixPath(unquote(parsed.path))
    if (not parsed.scheme and not parsed.netloc and value.startswith('/assets/resources/')
            and '..' not in path.parts and '\\' not in str(path)):
        file = (root / str(path).lstrip('/')).resolve()
        if file.is_relative_to((root / 'assets/resources').resolve()) and file.is_file():
            return value
    raise ValueError(f'Adresse de ressource invalide ou fichier absent : {value}')


def validate_guide(guide, root):
    if not isinstance(guide, dict):
        raise ValueError('Le mode d’emploi doit être un objet')
    text(guide.get('result'), 'guide.result')
    if 'start' in guide:
        if not isinstance(guide['start'], dict):
            raise ValueError('Les prérequis doivent être un objet')
        for field in ('where', 'access'):
            text(guide['start'].get(field), 'guide.start.' + field)
    if 'extension' in guide:
        text(guide['extension'], 'guide.extension')
    if 'extension_title' in guide:
        text(guide['extension_title'], 'guide.extension_title')
        if 'extension' not in guide:
            raise ValueError('Le titre du prolongement doit accompagner son contenu')
    for field in ('preparation', 'checks'):
        values = items(guide.get(field), 'guide.' + field)
        if not values:
            raise ValueError(f'Le mode d’emploi doit préciser : {field}')
        for value in values:
            text(value, 'guide.' + field)
    for field, fields in (('tools', ('name', 'role')), ('steps', ('title', 'text'))):
        values = items(guide.get(field), 'guide.' + field)
        if not values:
            raise ValueError(f'Le mode d’emploi doit préciser : {field}')
        for value in values:
            if not isinstance(value, dict):
                raise ValueError(f'Objet attendu : guide.{field}')
            for name in fields:
                text(value.get(name), f'guide.{field}.{name}')
            if field == 'tools' and 'url' in value:
                resource_url(value['url'], root)


def validate(data, root):
    updated = date.fromisoformat(data['updated'])
    seen = set()
    published = []
    for item in items(data['resources'], 'resources'):
        if not isinstance(item, dict):
            raise ValueError('Chaque ressource doit être un objet')
        slug = text(item.get('slug'), 'slug')
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug) or slug in seen:
            raise ValueError('Identifiant de ressource invalide ou dupliqué')
        seen.add(slug)
        if type(item.get('published', False)) is not bool:
            raise ValueError(f'published doit être un booléen : {slug}')
        if not item.get('published', False):
            continue
        kind = item.get('kind', 'usage')
        if kind not in ('usage', 'astuce'):
            raise ValueError(f'Type de ressource inconnu : {slug}')
        icon = item.get('icon')
        if icon is not None and (not isinstance(icon, str) or icon not in ICONS):
            raise ValueError(f'Pictogramme inconnu : {slug}')
        for field in ('title', 'summary'):
            text(item.get(field), field)
        if 'topic' in item and (kind != 'usage' or not isinstance(item['topic'], str) or item['topic'] not in dict(USAGE_TOPICS)):
            raise ValueError(f'Thème de ressource inconnu : {slug}')
        if 'catalog_summary' in item:
            if kind != 'usage':
                raise ValueError('Le résumé de carte est réservé aux guides')
            text(item['catalog_summary'], 'catalog_summary')
        if 'summary_highlight' in item:
            highlight = text(item['summary_highlight'], 'summary_highlight')
            if item['summary'].count(highlight) != 1:
                raise ValueError(f'Le passage mis en évidence doit figurer une seule fois dans le résumé : {slug}')
        for field in ('catalog_title', 'catalog_outcome', 'quick_start', 'case_result', 'caution'):
            if field in item:
                if kind != 'usage':
                    raise ValueError(f'{field} est réservé aux guides')
                text(item[field], field)
        if 'short_title' in item:
            text(item['short_title'], 'short_title')
        for field in ('meta_description', 'meta_title', 'related_article'):
            if field in item:
                text(item[field], field)
        if 'faq' in item:
            if not item.get('cover') or not item['faq']:
                raise ValueError('Questions sans guide illustré : ' + slug)
            questions = set()
            for qa in items(item['faq'], 'faq'):
                if not isinstance(qa, dict):
                    raise ValueError('Question invalide : ' + slug)
                question = text(qa.get('question'), 'question')
                text(qa.get('answer'), 'answer')
                if question in questions:
                    raise ValueError('Question en double : ' + slug)
                questions.add(question)
        if 'experience' in item:
            text(item['experience'], 'experience')
        if kind == 'astuce':
            text(item.get('try_it'), 'try_it')
            if any(item.get(field) for field in ('paragraphs', 'prompts', 'tips', 'image', 'experience')) or 'guide' in item:
                raise ValueError(f'Une astuce contient son texte, « À essayer » et des liens facultatifs : {slug}')
        elif 'try_it' in item:
            raise ValueError(f'« À essayer » est réservé aux astuces : {slug}')
        if 'guide' in item:
            validate_guide(item['guide'], root)
            if not item.get('prompts'):
                raise ValueError(f'Un mode d’emploi doit proposer un prompt : {slug}')
        for field in ('paragraphs', 'tips'):
            for value in items(item.get(field, []), field):
                text(value, field)
        for prompt in items(item.get('prompts', []), 'prompts'):
            if not isinstance(prompt, dict):
                raise ValueError('Chaque prompt doit être un objet')
            text(prompt.get('title', 'Prompt à adapter'), 'prompt.title')
            text(prompt.get('text'), 'prompt.text')
        for doc in items(item.get('links', []), 'links'):
            if not isinstance(doc, dict):
                raise ValueError('Chaque lien doit être un objet')
            text(doc.get('label'), 'link.label')
            resource_url(doc.get('url'), root)
        if not any(item.get(field) for field in ('paragraphs', 'prompts', 'tips', 'links', 'try_it')):
            raise ValueError(f'Une ressource publiée doit avoir du contenu : {slug}')
        if 'updated' in item:
            date.fromisoformat(text(item['updated'], 'updated'))
        if 'cover' in item:
            cover = item['cover']
            if (not isinstance(cover, dict) or not item.get('guide') or not item.get('catalog_title')
                    or len(item.get('prompts', [])) != 1 or not item['guide'].get('start')
                    or not item.get('quick_start')
                    or len(item.get('tips', [])) != 1):
                raise ValueError(f'Guide illustré incomplet : {slug}')
            if 'title_size' in cover and cover['title_size'] not in ('court', 'moyen', 'long'):
                raise ValueError(f'Longueur du titre non reconnue : {slug}')
            for field in ('intro', 'closing', 'alt', 'checks_title'):
                text(cover.get(field), 'cover.' + field)
            for field in ('src', 'small'):
                src = resource_url(cover.get(field), root)
                if not src.startswith('/assets/resources/'):
                    raise ValueError(f'Image de couverture locale attendue : {slug}')
        if image := item.get('image'):
            if not isinstance(image, dict):
                raise ValueError('L’illustration doit être un objet')
            text(image.get('alt'), 'image.alt')
            if not image.get('src', '').startswith('/assets/resources/'):
                raise ValueError('Les illustrations doivent être locales : /assets/resources/')
            resource_url(image['src'], root)
            for field in ('width', 'height'):
                if type(image.get(field)) is not int or image[field] <= 0:
                    raise ValueError(f'Dimension d’illustration invalide : {slug}')
        published.append(item)
    return updated, published


def render_tools(guide):
    tools = ''
    for tool in guide['tools']:
        name = escape(tool['name'])
        if 'url' in tool:
            name = f'<a href="{escape(tool["url"])}">{name}</a>'
        tools += f'<div><dt>{name}</dt><dd>{escape(tool["role"])}</dd></div>'
    return tools


def render_start(guide, prefix, standalone=False):
    setup = guide.get('start')
    where = f'<p>{escape(setup["where"])}</p>' if setup else ''
    access = f'<p>{escape(setup["access"])}</p>' if setup else ''
    preparation = ''.join(f'<li>{escape(value)}</li>' for value in guide['preparation'])
    start = f'''<section class="guide-start" aria-labelledby="{prefix}-start"><h4 id="{prefix}-start">Pour démarrer</h4>
     {where}<ul id="{prefix}-prepare">{preparation}</ul></section>'''
    tools = render_tools(guide)
    if standalone:
        return f'''<section class="guide-preparation" aria-labelledby="{prefix}-start">
     <h4 id="{prefix}-start">Pour démarrer</h4>
     <div class="guide-access" id="{prefix}-access">{access}</div>
     <div class="guide-start">{where}<ul id="{prefix}-prepare">{preparation}</ul></div>
     <details class="guide-tools-disclosure" id="{prefix}-tools"><summary>Les outils et leurs accès</summary><dl class="guide-tools">{tools}</dl></details>
    </section>'''
    return start + f'<details class="guide-tools-disclosure" id="{prefix}-tools"><summary>Installation et accès</summary>{access}<dl class="guide-tools">{tools}</dl></details>'


def render_guide(guide, prefix):
    steps = ''.join(f'<li><h5>{escape(step["title"])}</h5><p>{escape(step["text"])}</p></li>' for step in guide['steps'])
    return f'<section class="guide-section" aria-labelledby="{prefix}-steps"><h4 id="{prefix}-steps">{render_icon("list", "section-icon")}Les étapes</h4><ol class="guide-steps">{steps}</ol></section>'


def render_links(links):
    if not links:
        return ''
    return '<ul class="resource-links" aria-label="Documents et liens utiles">' + ''.join(
        f'<li><a class="text-link" href="{escape(doc["url"])}">{escape(doc["label"])} <span aria-hidden="true">→</span></a></li>'
        for doc in links) + '</ul>'


def render_faq(item):
    if not item.get('faq'):
        return ''
    rows = ''.join(
        f'<details id="question-{i}"><summary>{escape(qa["question"])}</summary>'
        f'<p>{escape(qa["answer"])}</p></details>' for i, qa in enumerate(item['faq'], 1))
    return ('<section class="guide-notes guide-questions" aria-labelledby="questions">'
            '<h3 class="eyebrow" id="questions">Questions fréquentes</h3>' + rows + '</section>')


def render_illustrated(item, asset, template, byline, number, total):
    """Le texte, les étapes et la copie utilisent la même source que le guide classique."""
    guide, cover, prompt = item['guide'], item['cover'], item['prompts'][0]

    def list_items(values):
        return ''.join(f'<li>{escape(value)}</li>' for value in values)

    steps = ''.join(
        f'<li><details{" open" if i == 1 else ""}><summary><span aria-hidden="true">{i:02}</span>'
        f'{escape(step["title"])}</summary><p>{escape(step["text"])}</p></details></li>'
        for i, step in enumerate(guide['steps'], 1))
    # La précaution reste visible. Les modalités de connexion sont alors dans les outils.
    access = escape(guide['start']['access'])
    caution = '' if cover.get('access_first') else escape(item.get('caution', ''))
    extension = guide.get('extension')
    return template.substitute(
        prefix='resource-' + item['slug'], number=f'{number:02}', total=f'{total:02}',
        title_size=f' data-title="{cover["title_size"]}"' if 'title_size' in cover else '',
        title=escape(item['catalog_title']), intro=escape(cover['intro']), closing=escape(cover['closing']),
        image=escape(asset(cover['src'])), small=escape(asset(cover['small'])), alt=escape(cover['alt']),
        arrow=render_icon('arrow-right', 'action-icon'), copy=render_icon('copy', 'action-icon'),
        where=escape(guide['start']['where']), start_note=caution or access,
        access_detail=f'\n     <p>{access}</p>' if caution else '',
        preparation=list_items(guide['preparation']), tools=render_tools(guide), steps=steps,
        quick_start=escape(item['quick_start']), checks=list_items(guide['checks']),
        checks_title=escape(cover['checks_title']), links=render_links(item.get('links')),
        extension_title=escape(guide.get('extension_title', 'Pour poursuivre') if extension else 'Mon conseil'),
        extension=f'\n    <p>{escape(extension)}</p>' if extension else '', tip=escape(item['tips'][0]),
        prompt_title=escape(prompt['title']), prompt=escape(prompt['text']), byline=byline, faq=render_faq(item))


def render_resource(item, asset, standalone=False, byline=''):
    """Le texte fourni reste du texte : tout HTML est échappé à la génération."""
    prefix = 'resource-' + item['slug']
    heading = f'<h3 id="{prefix}-title"><a href="#{prefix}">{render_icon(item.get("icon"))}<span>{escape(item["title"])}</span></a></h3>'
    summary_anchor = f' id="{prefix}-experience"' if item.get('kind') != 'astuce' and not item.get('experience') else ''
    summary = f'<p class="resource-summary"{summary_anchor}>{escape(item["summary"])}</p>'
    if item.get('kind') == 'astuce':
        return f'''<article class="resource-astuce" id="{prefix}" aria-labelledby="{prefix}-title">
   <details>
    <summary id="{prefix}-title">{render_icon(item.get("icon"))}<span>{escape(item["title"])}</span></summary>
   <div class="resource-copy">{summary}
    <div class="resource-try" data-copy-scope>
     <p class="resource-try-text"><strong>À essayer :</strong> <span id="{prefix}-try-text" tabindex="-1">{escape(item['try_it'])}</span></p>
     <button class="resource-try-copy" type="button" data-copy="{prefix}-try-text" aria-label="Copier la requête : {escape(item['title'])}" hidden>Copier</button>
     <p class="copy-feedback" role="status" aria-live="polite" aria-atomic="true"></p>
    </div>{render_links(item.get('links'))}
   </div>
   </details>
  </article>'''
    content = ''.join(f'<p>{escape(p)}</p>' for p in item.get('paragraphs', []))
    if standalone and item.get('quick_start'):
        content += f'''<section class="guide-onramp" aria-labelledby="{prefix}-first-step">
      <h4 id="{prefix}-first-step">Commencer simplement</h4>
      <p>{escape(item["quick_start"])}</p>
      <a class="text-link" href="#{prefix}-steps">Voir les étapes détaillées <span aria-hidden="true">↓</span></a>
     </section>'''
    if standalone and item.get('case_result'):
        content += f'<p class="guide-case-result"><strong>Dans mon expérience :</strong> {escape(item["case_result"])}</p>'
    if standalone and item.get('caution'):
        content += f'<p class="guide-caution"><strong>À savoir :</strong> {escape(item["caution"])}</p>'
    if experience := item.get('experience'):
        content += f'<section class="guide-experience" aria-labelledby="{prefix}-experience"><h4 id="{prefix}-experience">Ce que j’ai réalisé</h4><p>{escape(experience)}</p></section>'
    if guide := item.get('guide'):
        content += f'<p class="guide-result"><strong>À obtenir :</strong> {escape(guide["result"])}</p>'
        if standalone:
            content += render_start(guide, prefix, standalone=True)
    if image := item.get('image'):
        content += f'<figure class="resource-figure"><img src="{escape(asset(image["src"]))}" alt="{escape(image["alt"])}" width="{image["width"]}" height="{image["height"]}" loading="lazy" decoding="async"></figure>'
    for index, prompt in enumerate(item.get('prompts', []), 1):
        prompt_id = f'{prefix}-prompt-{index}'
        content += f'''<section class="resource-prompt" id="{prompt_id}" aria-labelledby="{prompt_id}-title" data-copy-scope>
      <h4 class="visually-hidden" id="{prompt_id}-title">{escape(prompt.get('title', 'Prompt à adapter'))}</h4>
      <p class="prompt-kicker eyebrow">À vous d’essayer</p>
      <button class="button button-copy" type="button" data-copy="{prompt_id}-text" aria-describedby="{prompt_id}-title" hidden>{render_icon('copy', 'action-icon')}Copier le prompt</button>
      <details class="prompt-disclosure"><summary><span class="when-closed">Lire le prompt</span><span class="when-open">Masquer le prompt</span><span class="visually-hidden"> : {escape(prompt.get('title', 'Prompt à adapter'))}</span></summary>
       <pre id="{prompt_id}-text" tabindex="0" aria-labelledby="{prompt_id}-title">{escape(prompt['text'])}</pre>
      </details>
      <p class="prompt-instruction">Collez ce texte dans ChatGPT ou votre assistant IA, puis répondez à ses questions.</p>
      <p class="copy-feedback" role="status" aria-live="polite" aria-atomic="true"></p>
     </section>'''
    if guide := item.get('guide'):
        if not standalone:
            content += render_start(guide, prefix)
        content += render_guide(guide, prefix)
    if guide := item.get('guide'):
        checks = ''.join(f'<li>{escape(value)}</li>' for value in guide['checks'])
        content += f'<section class="guide-section" aria-labelledby="{prefix}-checks"><h4 id="{prefix}-checks">{render_icon("check-circle", "section-icon")}Les points à vérifier</h4><ul>{checks}</ul></section>'
        if extension := guide.get('extension'):
            title = escape(guide.get('extension_title', 'Pour poursuivre'))
            content += f'<section class="guide-extension" aria-labelledby="{prefix}-extension"><h4 id="{prefix}-extension">{title}</h4><p>{escape(extension)}</p></section>'
    if tips := item.get('tips'):
        if len(tips) == 1:
            content += f'<p class="resource-tip"><strong>Mon conseil :</strong> {escape(tips[0])}</p>'
        else:
            content += '<section class="resource-tips"><h4>Mes conseils</h4><ul>'
            content += ''.join(f'<li>{escape(tip)}</li>' for tip in tips) + '</ul></section>'
    content += render_links(item.get('links'))
    if standalone:
        if item.get('prompts'):
            actions = ''
            for index, prompt in enumerate(item['prompts'], 1):
                prompt_id = f'{prefix}-prompt-{index}'
                actions += f'''<div class="guide-action" data-copy-scope>
      <div class="guide-action-controls">
       <button class="button button-copy" type="button" data-copy="{prompt_id}-text" aria-describedby="{prompt_id}-title" hidden>{render_icon('copy', 'action-icon')}Copier le prompt</button>
       <a class="text-link" href="#{prompt_id}">Relire le prompt<span class="visually-hidden"> : {escape(prompt.get('title', 'Prompt à adapter'))}</span></a>
      </div>
      <p class="copy-feedback" role="status" aria-live="polite" aria-atomic="true"></p>
     </div>'''
            content += f'<section class="guide-finish" aria-labelledby="{prefix}-try-title"><h4 id="{prefix}-try-title">À vous d’essayer</h4>{actions}</section>'
        content = content.replace('<h4', '<h2').replace('</h4>', '</h2>').replace('<h5', '<h3').replace('</h5>', '</h3>')
        lead_anchor = '' if item.get('experience') else f' id="{prefix}-experience"'
        return f'''<article class="resource-entry guide-document" id="{prefix}" aria-labelledby="{prefix}-title">
    <header class="article-heading"><div class="guide-heading-mark">{render_icon(item.get('icon'))}<p class="eyebrow">Mode d’emploi</p></div>
     <h1 id="{prefix}-title">{escape(item['title'])}</h1>
     {byline}
     <p class="article-lead"{lead_anchor}>{escape(item['summary'])}</p>
    </header>
    <div class="resource-body">{content}</div>
   </article>'''
    label = 'Ouvrir le guide' if item.get('guide') else 'Voir le prompt' if len(item.get('prompts', [])) == 1 else 'Voir la méthode et les prompts' if item.get('prompts') else 'Lire la ressource'
    close_label = 'Refermer le guide' if item.get('guide') else 'Refermer la ressource'
    content += f'''<div class="guide-navigation">
     <button class="text-link guide-close" type="button" hidden>{close_label}</button>
     <a class="text-link" href="#choisir-usage">Choisir un autre usage</a>
    </div>'''
    return f'''<article class="resource-entry" id="{prefix}" aria-labelledby="{prefix}-title">
   {heading}
   <div class="resource-copy">{summary}</div>
   <details class="resource-details"><summary><span class="when-closed">{label}</span><span class="when-open">{close_label}</span><span class="visually-hidden"> : {escape(item['title'])}</span></summary>
    <div class="resource-body">{content}</div>
   </details>
  </article>'''


def path(item):
    return '/ressources/' + item['slug'] + '/'


def public_url(item):
    return RESOURCE_URL + ('#resource-' + item['slug'] if item.get('kind') == 'astuce' else item['slug'] + '/')


def render_text(item):
    """Version textuelle des contenus publics, avec les prompts intégraux."""
    sections = ['### ' + item['title'], 'Source : ' + public_url(item), item['summary']]
    if item.get('quick_start'):
        sections.append('Premier essai\n' + item['quick_start'])
    if item.get('case_result'):
        sections.append('Dans mon expérience\n' + item['case_result'])
    if item.get('caution'):
        sections.append('À savoir\n' + item['caution'])
    if item.get('experience'):
        sections.append(item['experience'])
    sections.extend(item.get('paragraphs', []))
    if guide := item.get('guide'):
        sections.extend(['Résultat attendu\n' + guide['result'], 'Pour démarrer'])
        if start := guide.get('start'):
            sections.extend([start['where'], start['access']])
        sections.append('\n'.join('- ' + value for value in guide['preparation']))
        sections.append('Outils\n' + '\n'.join('- ' + tool['name'] + ' : ' + tool['role']
                        + (' (' + tool['url'] + ')' if tool.get('url') else '') for tool in guide['tools']))
        sections.append('Étapes\n' + '\n\n'.join(f'{i}. {step["title"]}\n{step["text"]}'
                        for i, step in enumerate(guide['steps'], 1)))
        sections.append('À vérifier\n' + '\n'.join('- ' + value for value in guide['checks']))
        if guide.get('extension'):
            sections.append(guide.get('extension_title', 'Pour aller plus loin') + '\n' + guide['extension'])
    for prompt in item.get('prompts', []):
        sections.append(prompt.get('title', 'Prompt à adapter') + '\n\n' + prompt['text'])
    if item.get('try_it'):
        sections.append('À essayer\n' + item['try_it'])
    if item.get('tips'):
        sections.append('Conseil\n' + '\n'.join(item['tips']))
    for link in item.get('links', []):
        sections.append(f'[{link["label"]}]({link["url"]})')
    if item.get('faq'):
        sections.append('Questions fréquentes')
        sections.extend(qa['question'] + '\n' + qa['answer'] for qa in item['faq'])
    return '\n\n'.join(sections)


def render_card(item, asset, topic, first, legacy):
    # Anciennes ancres conservées aussi sans JavaScript, au niveau de la carte.
    prefix = 'resource-' + item['slug']
    aliases = [topic, topic + '-title'] if first else []
    for anchor in re.findall(r'\bid="([^"]+)"', render_resource(item, asset, standalone=True)):
        if anchor != prefix:
            legacy[anchor] = path(item) + '#' + anchor
            if anchor not in (prefix + '-title', prefix + '-experience'):
                aliases.append(anchor)
    anchors = ''.join(f'<span class="resource-anchor" id="{key}" aria-hidden="true"></span>' for key in aliases)
    title = escape(item.get('catalog_title', item['title']))
    result = escape(item.get('catalog_outcome', item.get('catalog_summary', item['summary'])))
    action = 'Ouvrir le guide' if item.get('guide') else 'Voir la ressource'
    return f'''<article class="resource-card" data-topic="{topic}" id="{prefix}" aria-labelledby="{prefix}-title">
    {anchors}<a class="resource-card-link" href="{path(item)}" aria-labelledby="{prefix}-read {prefix}-title" aria-describedby="{prefix}-experience">
     <span class="card-mark">{render_icon(item.get('icon'))}</span>
     <h3 id="{prefix}-title">{title}</h3>
     <p id="{prefix}-experience">{result}</p>
     <span class="resource-card-action"><span id="{prefix}-read">{action}</span>{render_icon("arrow-right", "card-arrow")}</span>
    </a>
   </article>'''


def usage_groups(published):
    usages = [item for item in published if item.get('kind', 'usage') == 'usage']
    groups = [(slug, title, [item for item in usages if item.get('topic') == slug])
              for slug, title in USAGE_TOPICS]
    groups = [group for group in groups if group[2]]
    ungrouped = [item for item in usages if not item.get('topic')]
    if ungrouped:
        groups.append(('autres-usages', 'Autres usages' if groups else 'Modes d’emploi', ungrouped))
    return groups


def ordered_usages(published):
    return [item for _, _, entries in usage_groups(published) for item in entries]


def catalog_nav(published):
    links = []
    for kind, anchor, label in [('usage', 'cas-usage', 'guide'), ('astuce', 'astuces', 'astuce')]:
        count = sum(item.get('kind', 'usage') == kind for item in published)
        if count:
            plural = 's' if count > 1 else ''
            links.append(f'<a class="text-link" href="#{anchor}">{count} {label}{plural}<span class="arrow" aria-hidden="true">↓</span></a>')
    if not links:
        return ''
    return '<nav aria-label="Rubriques des ressources">' + ''.join(links) + '</nav>'


def render_collection(published, asset):
    if not published:
        return EMPTY_STATE
    legacy = {}
    sections = []
    cards = [render_card(item, asset, topic, i == 0, legacy)
             for topic, _, group in usage_groups(published) for i, item in enumerate(group)]
    if cards:
        sections.append('''<section id="cas-usage" aria-labelledby="usage-index-title">
   <h2 class="visually-hidden" id="usage-index-title">Guides</h2>
   <div class="resources-grid">''' + '\n'.join(cards) + '</div>\n  </section>')
    tips = [render_resource(item, asset) for item in published if item.get('kind') == 'astuce']
    if tips:
        sections.append('''<section id="astuces" aria-labelledby="astuces-title">
   <div class="tips-heading"><h2 id="astuces-title">Astuces</h2>
    <a class="text-link" href="#choisir-usage">Haut de page <span class="arrow" aria-hidden="true">↑</span></a></div>
   <div class="tips-list">''' + '\n'.join(tips) + '</div>\n  </section>')
    mapping = json.dumps(legacy, ensure_ascii=False).replace('<', '\\u003c')
    return '\n'.join(sections) + f'\n<script type="application/json" id="resource-guide-links">{mapping}</script>'


def structured_data(published, author):
    page = {
        '@type': 'CollectionPage' if published else 'WebPage',
        '@id': RESOURCE_URL + '#page', 'url': RESOURCE_URL,
        'name': 'Ressources | Le Passage IA',
        'description': RESOURCE_DESCRIPTION if published else 'Les ressources du Passage IA sont en préparation.',
        'inLanguage': 'fr-FR', 'author': {'@type': 'Person', **author},
        'isPartOf': {'@type': 'WebSite', '@id': SITE_URL + '/#website',
                     'name': 'Le Passage IA', 'url': SITE_URL + '/'},
        'breadcrumb': {'@id': RESOURCE_URL + '#breadcrumb'},
    }
    if published:
        page['mainEntity'] = {'@type': 'ItemList', 'numberOfItems': len(published), 'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'item': {
                '@type': 'CreativeWork', 'name': item['title'], 'description': item['summary'],
                'genre': 'Astuce' if item.get('kind') == 'astuce' else 'Cas d’usage',
                'url': public_url(item),
                'inLanguage': 'fr-FR', 'author': {'@type': 'Person', **author}}}
            for i, item in enumerate(published)]}
    return {'@context': 'https://schema.org', '@graph': [page, {
        '@type': 'BreadcrumbList', '@id': RESOURCE_URL + '#breadcrumb', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': 'Le Passage IA', 'item': SITE_URL + '/'},
            {'@type': 'ListItem', 'position': 2, 'name': 'Ressources', 'item': RESOURCE_URL}]}]}
