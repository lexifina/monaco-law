"""Writes Légimonaco's consolidation notes on the Constitution to constitution/notes.json, adds one line about them to
constitution/README.md, and optionally commits.

    python -X utf8 tools/constitution/notes_legimonaco.py --src DIR [--commit]

Source: https://legimonaco.mc/constitution (DIR/legimonaco_const.html, downloaded when missing). For every article
Légimonaco prints a consolidation history ("Historique de consolidation": the instrument that last changed the
article, e.g. "Loi n° 1.249 du 2 avril 2002") and sometimes numbered notes. Each becomes one notes entry:
{"provision": "Article 53", "note": "Loi n° 1.249 du 2 avril 2002", "source": ...} and, for a numbered note,
{"provision": "Article 53", "note": "<text of the note>", ...}. Notes printed before the first article
get provision "Constitution (préambule)"; Légimonaco's editorial notes ("Notes de la rédaction") are attached to
the provision that carries their reference mark. The script prints how many articles carry a history and checks that they are exactly
the articles the repository's commit for Loi n° 1.249 changed.
The status list records nothing: Légimonaco marks no article as repealed or suspended.
--commit: one commit, Kind: documentation, author and committer Lexifina, dated now.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
URL = 'https://legimonaco.mc/constitution'
LINE = ('Notes : notes.json reprend l\'historique de consolidation et les notes de Légimonaco, article par article.')
CHANGED_1249 = {10, 11, 14, 18, 30, 35, 46, 53, 54, 58, 67, 70, 71, 79, 87}


def plain(s: str) -> str:
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', type=Path, required=True)
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    f = a.src / 'legimonaco_const.html'
    if not f.exists():
        with urllib.request.urlopen(urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0'}), timeout=90) as r:
            f.write_bytes(r.read())
    t = f.read_text(encoding='utf-8')
    notes = []
    end = t.index('<aside class=" editoNotes"')
    first = t.index('<section class="section art"')
    with_history = set()
    sections = list(re.finditer(r'<section class="section art"[^>]*data-title="([^"]+)"', t[:end]))
    for k, m in enumerate(sections):
        title = m.group(1)
        body = t[m.end():sections[k + 1].start() if k + 1 < len(sections) else end]
        aside = re.search(r'<aside class="histo[^"]*"[^>]*>(.*?)</aside>', body, re.S)
        if not aside:
            continue
        a_html = aside.group(1)
        for u in re.findall(r'<u [^>]*>(.*?)</u>', a_html.split('<ol', 1)[0], re.S):
            notes.append({'provision': title, 'note': plain(u), 'source': URL})
        for li in re.findall(r'<li[^>]*>(.*?)</li>', a_html, re.S):
            notes.append({'provision': title, 'note': plain(li), 'source': URL})
        n = re.search(r'(\d+)', title)
        if n:
            with_history.add(int(n.group(1)))
    # editorial notes ("Notes de la rédaction"), attached to the provision whose text carries the reference mark
    edito = t[end:t.index('</aside>', end)]
    for nid, back, body in re.findall(r'<li class="editoNotes_it" id="([^"]+)">.*?href="#([^"]+)".*?'
                                      r'<div class="editoNotes_itco">(.*?)</div>', edito, re.S):
        pos = t.find(f'id="{back}"')
        prov = 'Constitution (préambule)' if pos < first else next(
            (m.group(1) for m in reversed(sections) if m.start() < pos), 'Constitution')
        notes.append({'provision': prov, 'note': 'Note de la rédaction : ' + plain(body), 'source': URL})
    same = with_history == CHANGED_1249
    print(f'{len(notes)} notes; articles with a history: {sorted(with_history)}; equal to the Loi n° 1.249 commit: {same}')
    c = ROOT / 'constitution'
    (c / 'notes.json').write_text(json.dumps({'status': [], 'notes': notes}, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8', newline='\n')
    readme = subprocess.run(['git', '-C', str(ROOT), 'show', 'HEAD:constitution/README.md'], capture_output=True,
                            check=True).stdout.decode('utf-8')
    if LINE not in readme:
        readme = readme.rstrip('\n') + '\n\n' + LINE + '\n'
    (c / 'README.md').write_text(readme, encoding='utf-8', newline='\n')
    if a.commit and same:
        env = dict(os.environ, GIT_AUTHOR_NAME='Lexifina', GIT_AUTHOR_EMAIL='monaco-law@lexifina.com',
                   GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL='monaco-law@lexifina.com')
        env.pop('GIT_AUTHOR_DATE', None)
        env.pop('GIT_COMMITTER_DATE', None)
        msg = ('constitution/notes.json : historique de consolidation et notes de Légimonaco\n\n'
               'Pour chaque article modifié, l\'instrument indiqué par Légimonaco (Loi n° 1.249 du 2 avril 2002) et\n'
               'les notes numérotées (article 53 : prise d\'effet aux prochaines élections, article 16 de la loi).\n\n'
               f'Source: {URL}\n'
               'Kind: documentation\n')
        subprocess.run(['git', '-C', str(ROOT), 'add', '--sparse', '--', 'constitution/notes.json',
                        'constitution/README.md', 'tools/constitution/notes_legimonaco.py'], check=True, env=env)
        subprocess.run(['git', '-C', str(ROOT), '-c', 'user.name=Lexifina', '-c', 'user.email=monaco-law@lexifina.com',
                        'commit', '-q', '-F', '-'], input=msg.encode('utf-8'), check=True, env=env)
    return 0 if same else 1


if __name__ == '__main__':
    sys.exit(main())
