"""Envoi SMTP. Les logos voyagent dans le mail : ils s'affichent sans téléchargement."""
import os
import smtplib
import ssl
from email.headerregistry import Address
from email.message import EmailMessage
from pathlib import Path

ASSETS = Path(__file__).parent.parent / "docs" / "assets"
LOGOS = {"arquus": "arquus-logo-dark.png", "huginn": "huginn-logo.png"}


def adresses(variable):
    return [a.strip() for a in os.environ.get(variable, "").split(",") if a.strip()]


def admin():
    """Reçoit les alertes et les envois de test. À défaut, le compte d'envoi."""
    return adresses("ADMIN_EMAIL") or adresses("SMTP_USER")


def preparer(destinataires, objet, texte, html=None):
    compte = os.environ["SMTP_USER"]
    msg = EmailMessage()
    msg["From"] = Address("HUGINN · Veille ARQUUS", addr_spec=compte)
    msg["To"] = ", ".join(destinataires)
    msg["Reply-To"] = compte
    msg["Subject"] = " ".join(objet.split())
    msg.set_content(texte)
    if html:
        msg.add_alternative(html, subtype="html")
        for cid, fichier in LOGOS.items():
            msg.get_payload()[1].add_related((ASSETS / fichier).read_bytes(), "image", "png",
                                             cid=f"<{cid}>", filename=fichier, disposition="inline")
    return msg


def envoyer(destinataires, objet, texte, html=None):
    msg = preparer(destinataires, objet, texte, html)
    with smtplib.SMTP(os.environ.get("SMTP_HOST") or "smtp.gmail.com",
                      int(os.environ.get("SMTP_PORT") or 587), timeout=60) as serveur:
        serveur.starttls(context=ssl.create_default_context())
        serveur.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        serveur.send_message(msg, to_addrs=destinataires)
    print(f"  ✓ Mail envoyé à {len(destinataires)} destinataire(s)")
