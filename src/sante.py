"""Suivi des sources : tableau de diagnostic et alerte quand une source tombe."""
import json
import os
from pathlib import Path

ETAT = Path(__file__).parent.parent / "data" / "sources_etat.json"
SEUIL = 2          # pannes de suite avant d'alerter
RAPPEL = 8         # puis un rappel toutes les 8 pannes


def afficher(bilan):
    """Tableau dans l'onglet Actions de GitHub (page du run)."""
    lignes = ["## Sources HUGINN", "", "| | Source | Articles récents | Dernier article | État |", "|---|---|---|---|---|"]
    for b in sorted(bilan, key=lambda b: not b["panne"]):
        etat = str(b["etat"]).replace("|", "/")
        lignes.append(f"| {'❌' if b['panne'] else '✅'} | {b['nom']} | {b['recents']} | {b['dernier']} | {etat} |")
    chemin = os.environ.get("GITHUB_STEP_SUMMARY")
    if chemin:
        with open(chemin, "a", encoding="utf-8") as f:
            f.write("\n".join(lignes) + "\n")


def suivre(bilan):
    """Compte les pannes de suite et renvoie les sources à signaler."""
    avant = json.loads(ETAT.read_text(encoding="utf-8")) if ETAT.exists() else {}
    apres = {b["nom"]: (avant.get(b["nom"], 0) + 1 if b["panne"] else 0) for b in bilan}
    ETAT.parent.mkdir(exist_ok=True)
    ETAT.write_text(json.dumps(apres, ensure_ascii=False, indent=1), encoding="utf-8")
    return [f"- {b['nom']} : {b['etat']} ({apres[b['nom']]} éditions de suite)\n  {b['url']}" for b in bilan
            if apres[b["nom"]] == SEUIL or (apres[b["nom"]] and apres[b["nom"]] % RAPPEL == 0)]
