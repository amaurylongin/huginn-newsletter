"""HUGINN, point d'entrée.

Modes (variable HUGINN_MODE) :
  envoi   → édition complète : mail à tous les destinataires et archive
  test    → même édition, envoyée à l'administrateur seul, sans archive
  sources → diagnostic des flux RSS, sans mail ni appel à Gemini
"""
import os
import sys
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import archiver
import llm
import mailer
import rss
import sante
from renderer import render_newsletter, render_texte

CONFIG = Path(__file__).parent.parent / "config"
MINIMUM = 2


def criteres():
    """Les critères sont dans le secret HUGINN_CRITERES : ils ne doivent jamais être dans le dépôt public."""
    texte = os.environ.get("HUGINN_CRITERES", "").strip()
    if not texte:
        raise RuntimeError("Secret HUGINN_CRITERES vide ou absent : ajouter les critères dans "
                           "Settings → Secrets and variables → Actions.")
    print("  Critères : secret HUGINN_CRITERES", flush=True)
    return texte


def main(mode):
    maintenant = datetime.now(timezone.utc)
    aujourdhui = maintenant.astimezone(ZoneInfo("Europe/Paris")).date()
    derniere = archiver.derniere_date()

    # Deux déclenchements sont programmés, le second en secours : un seul mail par semaine.
    if (mode == "envoi" and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and derniere and derniere.isocalendar()[:2] == aujourdhui.isocalendar()[:2]):
        print(f"Édition déjà envoyée cette semaine ({derniere}). Rien à faire.")
        return

    destinataires = mailer.adresses("RECIPIENTS")
    if mode == "envoi" and not destinataires:
        raise RuntimeError("Secret RECIPIENTS vide.")

    # Fenêtre : depuis la dernière édition, pour rattraper une semaine manquée (7 à 21 jours).
    jours = min(max((aujourdhui - derniere).days + 1 if derniere else 7, 7), 21)
    print(f"▸ Mode {mode}, articles des {jours} derniers jours\n\n▸ Sources")
    articles, bilan = rss.collecter(rss.lire_sources(CONFIG / "sources.txt"),
                                    maintenant - timedelta(days=jours), maintenant)
    sante.afficher(bilan)
    if mode == "sources":
        return

    alertes = sante.suivre(bilan) if mode == "envoi" else []
    deja, uniques = archiver.liens_deja_envoyes(), {}
    for a in articles:
        cle = rss.normaliser_lien(a["lien"])
        if cle not in deja:
            uniques.setdefault(cle, a)
    articles = list(uniques.values())
    print(f"\n▸ {len(articles)} article(s) nouveau(x)\n\n▸ Sélection")

    choix = llm.choisir(articles, criteres(),
                        archiver.titres_recents()) if len(articles) >= MINIMUM else []
    if len(choix) < MINIMUM:
        print("Pas assez d'articles : pas d'édition.")
        if mode == "envoi":
            mailer.envoyer(mailer.admin(), "HUGINN : pas d'édition cette semaine",
                           f"{len(articles)} article(s) nouveau(x), {len(choix)} retenu(s).\n\n" + "\n".join(alertes))
        return

    print(f"  {len(choix)} retenu(s)\n\n▸ Textes et photos")
    for a in choix:
        rss.completer(a, avec_photo=a["niveau"] != "en_bref")

    print("\n▸ Rédaction")
    llm.rediger(choix)
    for a in choix:
        print(f"  [{a['niveau']:<7}] {'photo' if a['photo'] else '  –  '} {a['source']} : {a['titre']}")

    numero = archiver.numero_suivant()
    html = render_newsletter(choix, numero, aujourdhui)
    texte = render_texte(choix, numero, aujourdhui)
    objet = f"HUGINN · {choix[0]['titre']}"

    print("\n▸ Envoi")
    if mode == "test":
        mailer.envoyer(mailer.admin(), f"[TEST] {objet}", texte, html)
        return
    mailer.envoyer(destinataires, objet, texte, html)
    archiver.archiver(render_newsletter(choix, numero, aujourdhui, pour_archive=True), aujourdhui, numero)
    if alertes:
        mailer.envoyer(mailer.admin(), f"HUGINN : {len(alertes)} source(s) en panne", "\n".join(alertes))


if __name__ == "__main__":
    mode = (os.environ.get("HUGINN_MODE") or "envoi").strip().lower()
    if mode not in ("envoi", "test", "sources"):
        sys.exit(f"Mode inconnu : {mode}")
    try:
        main(mode)
    except Exception as erreur:
        traceback.print_exc()
        # Affiche la cause en clair sur la page du run, dans « Annotations »
        print("::error title=HUGINN a échoué::" + " ".join(str(erreur).split())[:900], flush=True)
        if mode == "envoi":
            try:
                mailer.envoyer(mailer.admin(), "HUGINN : l'édition a échoué", traceback.format_exc())
            except Exception as e:
                print(f"Alerte impossible à envoyer : {e}")
        sys.exit(1)
