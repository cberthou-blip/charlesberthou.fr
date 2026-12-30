"""Signale à IndexNow les pages modifiées une fois leur publication vérifiée."""
import argparse
import concurrent.futures
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.error import URLError
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from site_config import SITE_URL, DOMAIN

ROOT = Path(__file__).resolve().parents[1]
ENDPOINT = 'https://api.indexnow.org/indexnow'


def pages(sitemap):
    result = {}
    for entry in ET.fromstring(sitemap):
        url = entry.findtext('{*}loc', '')
        path = url.removeprefix(SITE_URL + '/')
        if not url.startswith(SITE_URL + '/') or not re.fullmatch(r'(?:[a-z0-9-]+/)*', path):
            raise ValueError('Adresse inattendue dans le sitemap : ' + url)
        result[path + 'index.html'] = url
    return result


def selection(before):
    current = pages((ROOT / 'sitemap.xml').read_bytes())
    if not before:
        return current, []
    if not re.fullmatch('[a-f0-9]{40}', before):
        raise ValueError('Révision de départ invalide')
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT).decode()
    previous = pages(git('show', before + ':sitemap.xml'))
    changed = set(git('diff', '--name-only', '--no-renames', before, 'HEAD').splitlines())
    new = {p: url for p, url in current.items() if p in changed or p not in previous}
    return new, [u for p, u in previous.items() if p not in current]


def published(pair):
    path, url = pair
    try:
        with urlopen(Request(url, headers={'Cache-Control': 'no-cache'}), timeout=12) as response:
            return response.url == url and response.read() == (ROOT / path).read_bytes()
    except (URLError, TimeoutError):
        return False


def notify(current, removed, wait):
    keys = [p for p in ROOT.glob('*.txt') if re.fullmatch('[a-f0-9]{32}', p.stem)]
    if len(keys) != 1 or keys[0].read_text().strip() != keys[0].stem:
        raise ValueError('Fichier de validation IndexNow manquant ou incohérent')
    key = keys[0]
    pending = {key.name: SITE_URL + '/' + key.name, 'sitemap.xml': SITE_URL + '/sitemap.xml', **current}
    deadline = time.monotonic() + wait
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        while pending:
            checks = pool.map(published, pending.items())
            pending = {p: u for (p, u), ok in zip(pending.items(), checks) if not ok}
            if not pending:
                break
            if time.monotonic() >= deadline:
                raise RuntimeError('Publication non confirmée pour ' + str(len(pending)) + ' fichiers')
            time.sleep(12)
    payload = {'host': DOMAIN, 'key': key.stem, 'urlList': list(current.values()) + removed}
    request = Request(ENDPOINT, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json; charset=utf-8'})
    with urlopen(request, timeout=30) as response:
        if response.status not in (200, 202):
            raise RuntimeError('Réponse inattendue : ' + str(response.status))
        print(f'IndexNow HTTP {response.status} pour {len(payload["urlList"])} URL')


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--before', help='SHA avant publication. Sans cette option, sélection complète.')
    args.add_argument('--send', action='store_true', help='Envoi réel après contrôle de la mise en ligne')
    args.add_argument('--wait', type=int, default=0, help='Attente maximale de la publication en secondes')
    options = args.parse_args()
    current, removed = selection(options.before)
    print(f'{len(current)} pages publiées ou modifiées, {len(removed)} retirées')
    if options.send and (current or removed):
        notify(current, removed, options.wait)
