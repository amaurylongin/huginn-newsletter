"""Collecte des flux RSS, diagnostic des sources, texte et photo des articles."""
import html as htmllib
import re
import socket
import urllib.error
import urllib.request
from datetime import timezone, timedelta
from urllib.parse import urljoin, urlsplit

import feedparser
from dateutil import parser as date_parser

ENTETES = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
    "Accept": "application/rss+xml, application/xml, text/xml, text/html, */*",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.7",
}
# Formats que toutes les messageries affichent (Outlook classique ignore webp, avif et svg)
IMAGES_OK = ("image/jpeg", "image/jpg", "image/png", "image/gif")
IMAGE_INUTILE = re.compile(r"logo|favicon|avatar|gravatar|placeholder|pixel|feedburner|/emoji/", re.I)


# ── Outils ────────────────────────────────────────────────────

def telecharger(url, timeout=15, limite=4_000_000):
    """Renvoie (contenu, type MIME)."""
    req = urllib.request.Request(url, headers=ENTETES)
    with urllib.request.urlopen(req, timeout=timeout) as rep:
        return rep.read(limite), rep.headers.get_content_type()


def texte_brut(contenu):
    contenu = re.sub(r"(?is)<(script|style|figure|noscript)\b.*?</\1>", " ", contenu or "")
    contenu = re.sub(r"<[^>]+>", " ", contenu)
    return re.sub(r"\s+", " ", htmllib.unescape(contenu)).strip()


def normaliser_lien(url):
    """Même article = même clé, malgré http/https, www, paramètres et / final."""
    u = urlsplit(url.strip())
    hote = re.sub(r"^www\.", "", u.netloc.lower())
    # blogspot et quelques sites identifient l'article dans les paramètres
    params = "?" + u.query if re.search(r"(^|&)(p|id)=\d+", u.query) else ""
    return hote + u.path.rstrip("/") + params


# ── Sources ───────────────────────────────────────────────────

def lire_sources(chemin):
    sources = []
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#"):
            continue
        champs = [c.strip() for c in ligne.split("|")] + ["", "", ""]
        url = champs[0]
        sources.append({
            "url": url,
            "nom": champs[1] or re.sub(r"^www\.", "", urlsplit(url).netloc),
            "langue": champs[2] or "en",
            "type": champs[3] or "presse",
        })
    return sources


def collecter(sources, debut, fin):
    """Renvoie (articles, bilan). Le bilan dit POURQUOI une source ne donne rien."""
    articles, bilan = [], []
    for s in sources:
        trouves, etat, panne, dernier = [], "OK", False, None
        try:
            brut, _ = telecharger(s["url"])
            flux = feedparser.parse(brut)
            if not flux.entries:
                panne = True
                etat = ("page web, pas un flux RSS" if b"<html" in brut[:3000].lower()
                        else "flux vide ou illisible")
            else:
                trouves, dernier, sans_date = _entrees(flux.entries, s, debut, fin)
                if dernier is None:
                    panne, etat = True, "aucune date lisible"
                elif not trouves:
                    etat = "OK, rien de nouveau"
                elif sans_date:
                    etat = f"OK ({sans_date} sans date, ignorés)"
        except urllib.error.HTTPError as e:
            panne = True
            sens = {403: "accès refusé aux robots", 404: "adresse introuvable",
                    410: "flux supprimé", 429: "trop de requêtes"}.get(e.code, "erreur du site")
            etat = f"HTTP {e.code} : {sens}"
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as e:
            panne, etat = True, f"site injoignable ({getattr(e, 'reason', e)})"
        except Exception as e:  # une source cassée ne doit jamais bloquer les autres
            panne, etat = True, f"erreur : {e}"
        articles += trouves
        bilan.append({"nom": s["nom"], "url": s["url"], "etat": etat, "panne": panne,
                      "recents": len(trouves), "dernier": dernier.date().isoformat() if dernier else "—"})
        print(f"  {'✗' if panne else '✓'} {s['nom']:<30} {len(trouves):>3} récent(s)  {etat}")
    return articles, bilan


def _entrees(entrees, source, debut, fin):
    trouves, dernier, sans_date = [], None, 0
    for e in entrees:
        date = _date(e)
        lien = e.get("link", "")
        if not lien.startswith("http"):
            continue
        if date is None:
            sans_date += 1
            continue
        dernier = max(dernier, date) if dernier else date
        if not (debut <= date <= fin + timedelta(hours=12)):
            continue
        contenu = " ".join(c.get("value", "") for c in (e.get("content") or []) if isinstance(c, dict))
        resume = e.get("summary") or e.get("description") or ""
        trouves.append({
            "titre_original": texte_brut(e.get("title")),
            "extrait": texte_brut(resume or contenu)[:600],
            "texte": texte_brut(contenu or resume),
            "lien": lien,
            "source": source["nom"], "langue": source["langue"], "type": source["type"],
            "date": date,
            "photo": _photo_du_flux(e, contenu + resume, lien),
        })
    return trouves, dernier, sans_date


def _date(entree):
    for champ in ("published", "updated", "created"):
        if entree.get(champ):
            try:
                d = date_parser.parse(str(entree[champ]))
                return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)
            except (ValueError, OverflowError):
                continue
    return None


# ── Photo : bienvenue, jamais obligatoire ─────────────────────

def _photo_du_flux(entree, contenu, lien):
    candidats = [m.get("url") for c in ("media_content", "media_thumbnail") for m in (entree.get(c) or [])]
    candidats += [x.get("href") or x.get("url") for x in (entree.get("enclosures") or [])
                  if str(x.get("type", "")).startswith("image/")]
    candidats += re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', contenu, re.I)
    for url in candidats:
        if url and not IMAGE_INUTILE.search(url):
            return urljoin(lien, htmllib.unescape(url))
    return None


def _photo_de_la_page(page, lien):
    for balise in re.findall(r"<meta\b[^>]*>", page, re.I):
        if re.search(r'(?:property|name)=["\'](?:og:image|twitter:image)["\']', balise, re.I):
            m = re.search(r'content=["\']([^"\']+)["\']', balise, re.I)
            if m and not IMAGE_INUTILE.search(m.group(1)):
                return urljoin(lien, htmllib.unescape(m.group(1)))
    return None


def _photo_valide(url):
    """La photo existe vraiment et s'affichera dans toutes les messageries."""
    if not url or not url.startswith("https://"):
        return False
    try:
        _, mime = telecharger(url, timeout=8, limite=2048)
        return mime in IMAGES_OK
    except Exception:
        return False


def completer(article, avec_photo=True):
    """Ajoute le texte complet et une photo vérifiée. Uniquement pour les articles retenus."""
    page = ""
    try:
        brut, mime = telecharger(article["lien"], timeout=12)
        if "html" in mime:
            page = brut.decode("utf-8", errors="ignore")
    except Exception as e:
        print(f"    · page non lue ({article['source']}) : {e}")
    if page:
        corps = re.sub(r"(?is)<(script|style|nav|footer|header|aside|form)\b.*?</\1>", " ", page)
        paragraphes = [texte_brut(p) for p in re.findall(r"(?is)<p\b[^>]*>(.*?)</p>", corps)]
        texte = " ".join(p for p in paragraphes if len(p) > 60)
        if len(texte) > len(article["texte"]):
            article["texte"] = texte
    if avec_photo:
        candidates = [_photo_de_la_page(page, article["lien"]) if page else None, article["photo"]]
        article["photo"] = next((u for u in candidates if _photo_valide(u)), None)
    else:
        article["photo"] = None
    return article
