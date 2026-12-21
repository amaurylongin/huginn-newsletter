"""Archives des éditions dans docs/ (GitHub Pages). Servent aussi de mémoire anti-doublon."""
import html as htmllib
import json
import os
import re
from datetime import datetime
from pathlib import Path

from renderer import render_archive_index, format_date
from rss import normaliser_lien

RACINE = Path(__file__).parent.parent
EDITIONS = RACINE / "docs" / "editions"
INDEX = RACINE / "docs" / "index.html"
NOM = re.compile(r"(\d{4}-\d{2}-\d{2})-edition-(\d+)\.html")


def _editions():
    """[(date, numéro, fichier)], de la plus ancienne à la plus récente."""
    trouvees = []
    for f in EDITIONS.glob("*.html") if EDITIONS.exists() else []:
        m = NOM.fullmatch(f.name)
        if m:
            trouvees.append((datetime.strptime(m[1], "%Y-%m-%d").date(), int(m[2]), f))
    return sorted(trouvees, key=lambda e: (e[0], e[1]))


def numero_suivant():
    return max((n for _, n, _ in _editions()), default=0) + 1


def derniere_date():
    e = _editions()
    return e[-1][0] if e else None


def liens_deja_envoyes():
    liens = set()
    for _, _, f in _editions():
        for url in re.findall(r'href="(https?://[^"]+)"', f.read_text(encoding="utf-8")):
            liens.add(normaliser_lien(htmllib.unescape(url)))
    return liens


def titres_recents(nb_editions=4):
    """Titres des dernières éditions, ancien et nouveau modèle de mail."""
    titres = []
    for _, _, f in _editions()[-nb_editions:]:
        page = f.read_text(encoding="utf-8")
        m = re.search(r'<script type="application/json" id="huginn">(.*?)</script>', page, re.S)
        if m:
            titres += [a["titre"] for a in json.loads(m[1])]
        else:
            titres += [htmllib.unescape(t) for t in
                       re.findall(r'font-size:16px;line-height:1\.3;color:#000000;">(.*?)</p>', page)]
    return titres


def archiver(page, date, numero):
    EDITIONS.mkdir(parents=True, exist_ok=True)
    fichier = EDITIONS / f"{date:%Y-%m-%d}-edition-{numero:03d}.html"
    fichier.write_text(page, encoding="utf-8")
    editions = [{"filename": f.name, "date_label": format_date(d), "number": n,
                 "number_padded": f"{n:03d}", "url": f"editions/{f.name}"} for d, n, f in reversed(_editions())]
    INDEX.write_text(render_archive_index(editions, os.environ.get("GH_PAGES_URL", "")), encoding="utf-8")
    print(f"  ✓ {fichier.name} archivée ({len(editions)} éditions)")
