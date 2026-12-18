"""Origine publique commune à GitHub Pages et aux fichiers générés."""
from pathlib import Path
import re

DOMAIN = (Path(__file__).resolve().parents[1] / 'CNAME').read_text(encoding='ascii').strip()
if not re.fullmatch(r'[a-z0-9-]+(?:[.][a-z0-9-]+)+', DOMAIN):
    raise ValueError('Le fichier CNAME doit contenir un seul nom de domaine')
SITE_URL = 'https://' + DOMAIN
