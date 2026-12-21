"""Rendu HTML du mail et des archives (Jinja2)."""
import json
import os
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(loader=FileSystemLoader(str(Path(__file__).parent.parent / "templates")),
                  autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)

MOIS = ["", "janvier", "février", "mars", "avril", "mai", "juin",
        "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def format_date(d):
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month]} {d.year}"


def format_jour(d):
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month]}"


def render_newsletter(articles, numero, date, pour_archive=False):
    """Le mail et l'archive partagent le même modèle ; seule l'adresse des logos change."""
    pages = os.environ.get("GH_PAGES_URL", "").rstrip("/")
    donnees = [{"titre": a["titre"], "lien": a["lien"], "niveau": a["niveau"]} for a in articles]
    return env.get_template("newsletter.html").render(
        phare=articles[0],
        a_lire=[a for a in articles if a["niveau"] == "a_lire"],
        en_bref=[a for a in articles if a["niveau"] == "en_bref"],
        apercu=" · ".join(a["titre"] for a in articles[1:4]),
        numero=f"{numero:03d}", date=format_date(date), jour=format_jour,
        logo_arquus="../assets/arquus-logo-dark.png" if pour_archive else "cid:arquus",
        logo_huginn="../assets/huginn-logo.png" if pour_archive else "cid:huginn",
        archives=f"{pages}/" if pages else "",
        contact=os.environ.get("SMTP_USER", ""),
        donnees=json.dumps(donnees, ensure_ascii=False).replace("<", "\\u003c") if pour_archive else "",
    )


def render_texte(articles, numero, date):
    """Version texte brut, pour les messageries sans HTML."""
    lignes = [f"HUGINN n° {numero:03d}, {format_date(date)}", ""]
    for a in articles:
        lignes += [a["titre"]] + ([a["resume"]] if a["resume"] else []) + [f"{a['source']} : {a['lien']}", ""]
    return "\n".join(lignes)


def render_archive_index(editions, gh_pages_url=""):
    return env.get_template("archive_index.html").render(editions=editions, gh_pages_url=gh_pages_url.rstrip("/"))
