"""SAÉ 15 – acquisition périodique selon le TP1, partie 3."""
import json
import time
import requests
from analyse import actualiser

URL = "https://portail-api-data.montpellier.fr/ngsi-ld/v1/entities?type="


def lire_sites(type_site, delai):
    # Même requête que test1.py. Un délai limite évite de bloquer la boucle.
    reponse = requests.get(URL + type_site + "&limit=1000", timeout=delai)
    reponse.raise_for_status()
    sites = reponse.json()
    if not isinstance(sites, list):
        raise ValueError("Réponse inattendue")
    return sites


def extraire(sites, mode, maintenant):
    """Garder les sites ouverts de Montpellier dont la mesure est récente."""
    mesures = []
    for site in sites:
        try:
            if mode == "voiture":
                if site["insee"]["value"] != 34172 or site["status"]["value"] != "Open":
                    continue
                nom = site["name"]["value"]
                total = site["totalSpotNumber"]["value"]
                places = site["availableSpotNumber"]
            else:
                adresse = site["address"]["value"]
                if adresse["addressLocality"] != "Montpellier" or site["status"]["value"] != "working":
                    continue
                nom = adresse["streetAddress"]
                total = site["totalSlotNumber"]["value"]
                places = site["freeSlotNumber"]
                stock = site["availableBikeNumber"]
                if stock["value"] + places["value"] != total or stock["observedAt"] != places["observedAt"]:
                    continue
            libres = places["value"]
            date = places["observedAt"]
            # L'API date ses mesures en UTC, avec le suffixe Z.
            instant = time.strptime(date[:19], "%Y-%m-%dT%H:%M:%S")
            age = maintenant - (time.mktime(instant) - time.timezone)
            if not date.endswith("Z") or not -60 <= age <= 1800:
                continue
            if total > 0 and 0 <= libres <= total:
                mesures.append([nom, libres, total, date])
        except (KeyError, TypeError, ValueError):
            continue
    return mesures


def journal(message):
    with open("suivi.txt", "a", encoding="utf8") as f:
        f.write(time.strftime("%d/%m/%Y %H:%M:%S ") + str(message) + "\n")


def relever(p, passages, debut, fin):
    """Réessayer les sources manquantes sans effacer les succès."""
    periode = p["minutes"] * 60
    while time.time() < fin:
        maintenant = time.time()
        if maintenant < debut:
            time.sleep(min(60, debut - maintenant))
            continue
        numero = int((maintenant - debut) // periode)
        limite = min(fin, debut + (numero + 1) * periode)
        passage = passages.setdefault(numero, {})
        changement = False
        for mode, type_site in p["types"].items():
            reste = limite - time.time()
            if passage.get(mode) or reste < 2:
                continue
            try:
                sites = lire_sites(type_site, min(15, reste / 2))
                instant = time.time()
                mesures = extraire(sites, mode, instant)
                if not mesures:
                    raise ValueError("Aucune mesure valide")
                if time.time() >= limite:
                    break
                ligne = {"numero": numero, "instant": int(instant),
                         "instant_"+mode: int(instant), mode: mesures}
                with open(p["fichier"], "a", encoding="utf8") as f:
                    f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
                passage.update(ligne)
                changement = True
                journal(f"Passage {numero} : {len(mesures)} sites ({mode})")
            except Exception as erreur:
                journal(mode + " : " + str(erreur))
        if changement:
            actualiser(p)
        attente = max(0, limite - time.time())
        if not all(passage.get(mode) for mode in p["types"]):
            attente = min(30, attente)
        time.sleep(attente)


def lancer():
    with open("parametres.json", encoding="utf-8-sig") as fichier:
        p = json.load(fichier)
    debut = time.mktime(time.strptime(p["debut"], "%Y-%m-%d %H:%M"))
    fin = time.mktime(time.strptime(p["fin"], "%Y-%m-%d %H:%M"))
    while True:
        try:
            # Isoler une éventuelle ligne interrompue par une coupure de courant.
            with open(p["fichier"], "a+b") as f:
                if f.tell():
                    f.seek(-1, 2)
                    if f.read() != b"\n":
                        f.write(b"\n")
            passages = actualiser(p)
            relever(p, passages, debut, fin)
            actualiser(p)
            return
        except Exception as erreur:
            try:
                journal(erreur)
            except OSError:
                pass
            if time.time() >= fin:
                return
            time.sleep(min(30, max(0, fin-time.time())))


if __name__ == "__main__":
    lancer()
