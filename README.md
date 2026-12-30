# Le Passage IA · lepassageia.fr

Site éditorial statique de Charles Berthou, publié sur GitHub Pages depuis `main`. Il réunit dix articles complets, dix guides d’usage de l’IA et sept astuces. La newsletter reste disponible sur LinkedIn.

## Structure

| Emplacement | Rôle |
| --- | --- |
| `CNAME` et `scripts/site_config.py` | Domaine de publication et origine des liens absolus |
| `content/editions.json` | Métadonnées, images, dates et références des articles |
| `content/articles/` | Textes complets des articles |
| `content/resources.json` | Guides, prompts intégraux et astuces |
| `templates/` | Modèles des pages et enveloppe commune |
| `scripts/build.py` | Génération du HTML, du sitemap et des versions texte |
| `scripts/articles.py` | Validation des articles et références |
| `scripts/resources.py` | Validation, classement et rendu des ressources |
| `scripts/resource_icons.py` | Pictogrammes SVG locaux |
| `assets/passage/site.css` | Styles communs, accueil et articles |
| `assets/passage/resources-layout.css` | Styles des pages de lecture des guides |
| `assets/passage/resources-catalog.css` | Grille du catalogue et liste des astuces |
| `assets/passage/resources.js` | Copie des prompts et navigation vers leurs sections |
| `assets/passage/resources-catalog.js` | Anciennes ancres du catalogue, accès direct aux astuces et copie des requêtes |
| `tests/` | Contrôles éditoriaux, liens, référencement et interactions |

Les pages HTML à la racine, dans `articles/`, `ressources/` et les anciennes rubriques sont générées. Ne pas les modifier directement.

## Construire et vérifier

Python 3 et Node.js suffisent, sans installation de dépendance.

```sh
python3 scripts/build.py
python3 scripts/build.py --check
python3 -m unittest discover -s tests
node --test tests/resources.test.cjs tests/resources-catalog.test.cjs
```

`--check` ne modifie aucun fichier et échoue si une sortie manque ou diffère de sa source. Les tests vérifient notamment les liens et ancres, les références d’accessibilité, le sitemap, les métadonnées, les prompts complets et les comportements de copie.

Avant publication, contrôler également l’accueil, l’archive, un article, le catalogue et un guide sur mobile et ordinateur. Les styles et images portent une empreinte de contenu pour actualiser leur cache.

## Modifier un article

La une présente le dernier article et les trois précédents. La rubrique Articles les conserve tous. Les liens « Tous les articles » sous le titre du site et en fin de lecture ramènent à la carte correspondante. Les durées de lecture sont calculées à partir des textes. Une seule date est affichée si le texte a été intégré le jour de sa publication.

Le premier guide du catalogue apparaît sous la une. Pour prolonger une lecture par un guide précis, renseigner son identifiant dans le champ facultatif `related_guide` de l’article. Seuls les guides publiés sont proposés.

1. Modifier le fragment `content/articles/<slug>.html` et ses métadonnées dans `content/editions.json`
2. Conserver la date de publication d’origine dans `date`
3. Actualiser `integrated`, la date de dernière modification locale significative, ainsi que `updated` au niveau du fichier
4. Régénérer et vérifier les sorties

Les champs obligatoires sont `slug`, `title`, `date`, `theme`, `url`, `summary`, `alt`, `image`, `body` et `integrated`. L’image locale indique ses dimensions exactes et peut préciser un `srcset`. Les références facultatives `sources` contiennent `title`, `url` HTTPS et `note`.

Les fragments admettent `p`, `h2`, `h3`, `blockquote`, `ul`, `ol`, `li`, `strong`, `em`, `a`, `br` et `hr`. Les liens pointent vers une URL HTTPS ou un article local existant. Les scripts, événements, iframes et balises déséquilibrées bloquent la génération.

Les huit premiers textes proviennent des publications publiques de Charles sur LinkedIn, intégrées en octobre et novembre 2026. Une édition peut paraître sur le site avant sa diffusion sur LinkedIn. Omettre le champ `url` tant que le lien LinkedIn est inconnu, puis l’ajouter quand il est disponible. La durée de lecture est indicative, à raison de 220 mots par minute.

### Ajouter une version audio

Placer le MP3 final dans `assets/passage/audio/<slug>.mp3`. Le nom reprend exactement l’identifiant de l’article. Le générateur insère le lecteur entre le chapô et l’image uniquement pour cet article. La lecture démarre à la demande. Les commandes natives restent disponibles sans JavaScript.

Après diffusion, ajouter les liens directs de l’épisode dans `podcast_links` dans `content/editions.json`, comme pour `le-passage-a-2027`. Seules les plateformes renseignées apparaissent alors sous le lecteur. Sans ces liens, le lecteur invite à retrouver l’émission. Les logos du pied de page renvoient toujours aux pages de l’émission définies dans `PODCASTS` dans `scripts/build.py`.

Pour afficher la forme d’onde et la durée sans précharger le MP3, exécuter `python3 scripts/waveform.py assets/passage/audio/<slug>.mp3` avec FFmpeg installé. Conserver le fichier JSON produit à côté du MP3 et le recalculer si le son change. En son absence, le lecteur présente une barre de progression simple.

Régénérer le site et lancer les contrôles ci-dessus. Publier la piste avec l’article, en tenant compte des conditions de diffusion de la voix utilisée. Les fichiers du dépôt public sont accessibles dès leur envoi.

## Modifier une ressource

Chaque entrée de `content/resources.json` possède un `slug` stable, `published`, `kind` (`usage` ou `astuce`), `title`, `summary` et un pictogramme local `icon`.

- Un usage contient un `guide`, ses `prompts` complets et ses `tips`
- Le guide décrit `result`, `preparation`, `tools`, `steps` et `checks`, avec des indications `start` et un éventuel `extension`
- `short_title` fournit le libellé du guide suivant
- `meta_description` fournit un résumé propre aux résultats de recherche, sans modifier le contenu visible
- `topic` classe les usages dans `quotidien`, `creation` ou `decisions`
- `summary_highlight` conserve un extrait du résumé pour compatibilité
- `catalog_summary` conserve un résumé éditorial facultatif sans altérer le guide
- `catalog_title` indique l’action réalisable et `catalog_outcome` résume le résultat en une phrase sur la carte
- `quick_start` propose un premier essai accessible sans automatisation
- `case_result` présente un résultat personnel rapporté, distinct d’une preuve indépendante
- `caution` signale les limites, coûts, autorisations et précautions à vérifier
- Une astuce contient `try_it` et peut proposer des liens documentaires

Actualiser `updated` après une modification significative. `published: false` exclut l’entrée des pages, du sitemap et des exports texte. Le dépôt reste public : aucun brouillon ne doit contenir de donnée privée.

Pour une révision du seul catalogue, modifier `catalog_updated` à la racine du fichier. Le sitemap prend en compte cette date pour le catalogue et conserve la date des guides.

Le catalogue affiche une seule carte par guide et une liste d’astuces dépliables. Les raccourcis et les compteurs suivent les éléments publiés. Les anciennes ancres thématiques ciblent la première carte du groupe. Les liens directs vers une astuce l’ouvrent avec JavaScript. Les guides et astuces restent consultables sans script. Les requêtes des astuces sont copiables sans guillemets typographiques. En cas d’échec, le texte reste accessible pour une sélection manuelle.

Les anciennes ancres de catalogue rejoignent les sections correspondantes des guides. Sans JavaScript, elles conduisent à la fiche et à son lien de lecture. Les anciens champs optionnels `experience`, `paragraphs`, `links` et `image` restent compatibles avec le générateur.

Les récits distinguent les réalisations de Charles, les adaptations destinées au lecteur et les prolongements encore à configurer. Ils ne publient aucun bilan médical, montant patrimonial, adresse ou document privé. Les choix médicaux restent discutés avec les soignants ; les hypothèses financières sont à vérifier. La disponibilité des outils dépend du compte, de la plateforme et des permissions.

## Présentation et accessibilité

La palette et les polices locales Libre Caslon Display et DM Sans constituent la direction artistique du site. Leurs licences sont conservées dans `assets/passage/`. Le catalogue reste textuel, avec des pictogrammes décoratifs locaux. Les dix guides utilisent `templates/guide-illustre.html` et `assets/passage/guide-illustre.css`. Chaque couverture dispose de deux images WebP locales de 1 391 et 720 pixels de large. Le champ `updated` d’un guide permet de dater sa révision indépendamment des autres.

Dans `cover`, `checks_title` nomme la rubrique de vérification. Le réglage facultatif `title_size` (court, moyen ou long) adapte le titre et réserve une colonne au dessin. Par défaut, la précaution éventuelle est visible dès le début de la méthode et les conditions d’accès figurent dans les outils. Choisir `access_first` pour présenter d’emblée les conditions d’accès lorsqu’elles contiennent déjà cette précaution. En l’absence de prolongement, le dernier volet présente le conseil du guide.

Le site fonctionne sans bibliothèque d’interface, traceur, formulaire ni contenu tiers intégré. Les articles et les guides sont lisibles sans JavaScript. Les interactions possèdent des états de focus, les retours de copie sont annoncés et les animations respectent la préférence de mouvement réduit.

Les contrôles responsive ne remplacent pas un essai avec un lecteur sur iPhone réel. Vérifier sur cet appareil la copie et le collage du prompt, les panneaux tactiles et le retour depuis l’assistant.

## Référencement et anciennes adresses

Les 21 pages éditoriales ont une canonique HTTPS unique, une description, des métadonnées de partage et des données structurées. L’auteur et le site utilisent des identifiants cohérents. Les dates de modification sont visibles dans les articles et guides et correspondent aux dates déclarées.

`sitemap.xml` ne contient que les pages indexables. `lastmod` reflète une modification significative et ne doit pas être avancé à chaque génération. `robots.txt` autorise les pages et leurs assets, et écarte les répertoires de sources techniques.

`llms.txt` donne les liens d’accès. `llms-full.txt` reprend les articles, les sources, les guides, les astuces et les prompts intégraux. Ce sont des formats de consultation complémentaires : ils ne garantissent ni classement ni citation par un moteur ou une IA.

Les migrations explicites sont définies dans `REDIRECTS` : `/blog/` rejoint `/articles/`, `/outils-ia/` et `/outils-ia/cas-usage/` rejoignent `/ressources/`. Les autres anciennes pages déjà redirigées restent compatibles. GitHub Pages sert des redirections HTML immédiates, sans statut HTTP 301 configurable par fichier.

Une adresse inconnue conserve une vraie réponse HTTP 404. Aucun script ne renvoie arbitrairement les anciens chemins d’articles vers l’accueil. Les pages retirées sans équivalent ne doivent pas être déclarées « corrigées » dans Search Console uniquement pour effacer un signalement.

Après une publication importante, vérifier le sitemap dans la propriété Search Console `https://lepassageia.fr/`, puis inspecter les nouvelles pages prioritaires. Les rapports et l’indexation se mettent à jour avec un délai propre à Google.

## Pages et recherche

Les champs facultatifs `meta_title` et `meta_description` précisent le titre HTML et la description. Le titre de lecture reste indépendant. Les liens entre textes et guides utilisent `related_guide` dans les éditions et `related_article` dans les guides. Les entrées `faq` des guides illustrés contiennent une question et sa réponse, reprises dans le HTML, le JSON-LD et le texte intégral. La page À propos est générée depuis `templates/about.html`.

## IndexNow

Le fichier de validation public IndexNow doit rester à la racine. Après une publication sur main, le workflow vérifie en ligne les pages modifiées et le sitemap avant de signaler les changements. Pour contrôler manuellement la sélection, exécuter `python3 scripts/indexnow.py --before SHA_AVANT_PUBLICATION`, avec le SHA complet. Seul `--send` effectue un envoi. Sans révision de départ, la sélection couvre le sitemap complet. Une réponse HTTP 200 ou 202 ne garantit pas une indexation.
