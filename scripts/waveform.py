#!/usr/bin/env python3
"""Calcule les niveaux du MP3 pour le lecteur. FFmpeg ne sert qu’à cette étape facultative."""
from array import array
from hashlib import sha256
import argparse
import json
from pathlib import Path
import subprocess


def waveform(path, ffmpeg):
    raw = subprocess.check_output([
        ffmpeg, '-nostdin', '-v', 'error', '-i', str(path), '-vn',
        '-ac', '1', '-ar', '8000', '-f', 's16le', '-',
    ])
    if not raw:
        raise ValueError('Piste audio vide')
    samples = array('h', raw)
    count = min(420, len(samples))
    levels = []
    for index in range(count):
        a = index * len(samples) // count
        b = (index + 1) * len(samples) // count
        levels.append((sum(x * x for x in samples[a:b]) / (b - a)) ** 0.5)
    peak = max(levels) or 1
    return {'version': sha256(path.read_bytes()).hexdigest()[:10],
            'duration': round(len(samples) / 8000, 4),
            'peaks': [round(100 * value / peak) for value in levels]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mp3', type=Path)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    args = parser.parse_args()
    if args.mp3.suffix != '.mp3':
        parser.error('Fichier .mp3 attendu')
    target = args.mp3.with_suffix('.json')
    info = waveform(args.mp3, args.ffmpeg)
    target.write_text(json.dumps(info, separators=(',', ':')) + '\n', encoding='utf-8')
    print(target)
