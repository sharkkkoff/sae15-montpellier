"""Publie la page via GitHub CLI, sans lire ni stocker de jeton dans le projet."""
import base64
import json
import sys
from pathlib import Path
import subprocess
import time

DEPOT = "sharkkkoff/sae15-montpellier"
URL = "repos/" + DEPOT + "/contents/index.html"
MARQUE = b"<!-- SAE15-Montpellier-vacances -->"


def api(*arguments, corps=None):
    commande = [sys.argv[1] if len(sys.argv) > 1 else "gh", "api", "--hostname", "github.com", *arguments]
    resultat = subprocess.run(commande, capture_output=True, timeout=22,
                              input=json.dumps(corps).encode() if corps else None)
    if resultat.returncode:
        raise RuntimeError("GitHub indisponible ou connexion a verifier")
    return json.loads(resultat.stdout)


def synchroniser():
    page = Path("index.html").read_bytes()
    cache = Path(".derniere-publication")
    if cache.exists() and cache.read_bytes() == page:
        return
    if MARQUE not in page or not page.strip().endswith(b"</html>"):
        raise ValueError("Page incomplete")
    info = api(URL + "?ref=main")
    avant = base64.b64decode(info["content"])
    if MARQUE not in avant:
        raise ValueError("Page distante inconnue")
    if avant != page:
        corps = {"branch": "main", "sha": info["sha"],
                 "message": "Relevé Montpellier " + time.strftime("%d/%m/%Y %H:%M"),
                 "content": base64.b64encode(page).decode("ascii")}
        api(URL, "--method", "PUT", "--input", "-", corps=corps)
    cache.write_bytes(page)
    return "index.html synchronise"


if __name__ == "__main__":
    try:
        message = synchroniser()
    except Exception as erreur:
        message = type(erreur).__name__ + " - echec, nouvelle tentative dans une minute"
    if message:
        with open("publication.log", "a", encoding="utf8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M ") + message + "\n")

