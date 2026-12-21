"""Analyse uniquement les passages enregistrés par collecte.py."""
import time
import json

JOURS = "Lundi Mardi Mercredi Jeudi Vendredi Samedi Dimanche".split()


def texte(nom):
    return nom.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def pourcent(valeur):
    return f"{valeur:.1f} %".replace(".", ",")


def moyenne(valeurs):
    return sum(valeurs) / len(valeurs)


def graphique(titre, groupes):
    html = "<h3>" + titre + "</h3>"
    for nom in sorted(groupes):
        taux = moyenne(groupes[nom])
        html += f'<div class="ligne">{nom}<span><i style="width:{taux}%"></i></span><b>{pourcent(taux)}</b></div>'
    return html


def bilan(lignes, mode, titre, couleur):
    sites, heures, jours, dates = {}, {}, {}, {}
    total = libres = 0
    pleins = {}
    for ligne in lignes:
        date = time.localtime(ligne.get("instant_"+mode, ligne["instant"]))
        heure = time.strftime("%H h", date)
        jour = JOURS[date.tm_wday]
        for nom, places, capacite, utc in ligne.get(mode, []):
            taux = 100 * (capacite - places) / capacite
            total += capacite
            libres += places
            sites.setdefault(nom, {})[ligne["numero"]] = taux
            heures.setdefault(heure, []).append(taux)
            jours.setdefault(jour, []).append(taux)
            dates.setdefault(time.strftime("%Y-%m-%d", date), []).append(taux)
            if places == 0:
                cle = (nom, heure)
                pleins[cle] = pleins.get(cle, 0) + 1
    html = f'<section style="--encre:{couleur}"><h2>{titre}</h2>'
    if not sites:
        return html + "<p>Aucune mesure valide pour le moment.</p></section>", sites
    html += f"<p>{len(sites)} sites observés. Sur l’ensemble des places comptabilisées, {pourcent(100*(total-libres)/total)} occupées et {pourcent(100*libres/total)} libres.</p>"
    if len(dates) >= 7:
        pic = max(heures, key=lambda h: moyenne(heures[h]))
        fort = max(jours, key=lambda j: moyenne(jours[j]))
        html += f"<p>Sur les créneaux mesurés, les moyennes par site culminent à {pic} ({pourcent(moyenne(heures[pic]))}). Le jour le plus chargé est le {fort.lower()} ({pourcent(moyenne(jours[fort]))}).</p>"
    if pleins:
        nom, h = max(pleins, key=pleins.get)
        html += f"<p>Le plus de relevés complets pour un même site et une même tranche horaire concerne {texte(nom)} à {h} ({max(pleins.values())} relevés).</p>"
    else:
        html += "<p>Aucune saturation observée aux instants mesurés.</p>"
    html += '<div class="scroll"><table><tr><th>Site</th><th>Relevés</th><th>Occupation moyenne</th><th>Plein</th><th>Vide</th></tr>'
    for nom in sorted(sites):
        v = list(sites[nom].values())
        html += f"<tr><td>{texte(nom)}</td><td>{len(v)}</td><td>{pourcent(moyenne(v))}</td><td>{v.count(100)}</td><td>{v.count(0)}</td></tr>"
    html += '</table></div><div class="grille"><div>' + graphique("Par heure", heures)
    html += '</div><div>' + graphique("Par jour", jours) + graphique("Par date", dates)
    return html + "</div></div></section>", sites


def relais(autos, velos):
    # Comparer les variations simultanées, y compris entre sites éloignés.
    resultat = ""
    for a in ("Comédie", "Sabines", "Euromédecine", "Occitanie", "Pitot"):
        for b in sorted(set([a, "Foch", "Observatoire", "Les Arceaux"])):
            x, y = [], []
            auto, velo = autos.get(a, {}), velos.get(b, {})
            for k in auto:
                if k-1 in auto and k in velo and k-1 in velo:
                    x.append(auto[k]-auto[k-1])
                    y.append(velo[k]-velo[k-1])
            if len(x) < 100:
                continue
            mx, my = moyenne(x), moyenne(y)
            sx = sum((v-mx)**2 for v in x)
            sy = sum((v-my)**2 for v in y)
            if sx * sy > 0:
                r = sum((u-mx)*(v-my) for u,v in zip(x,y)) / (sx*sy)**0.5
                resultat += f"<tr><td>{a}</td><td>{b}</td><td>{len(x)}</td><td>{r:.3f}</td></tr>"
    if not resultat:
        return "<p>Pas encore assez de variations comparables.</p>"
    return '<div class="scroll"><table><tr><th>Parking</th><th>Station</th><th>Intervalles</th><th>Corrélation</th></tr>' + resultat + "</table></div>"


def actualiser(p):
    passages = {}
    with open(p["fichier"], "a+", encoding="utf8") as fichier:
        fichier.seek(0)
        for ligne in fichier:
            try:
                mesure = json.loads(ligne)
                passages.setdefault(mesure["numero"], {}).update(mesure)
            except json.JSONDecodeError:
                continue
    debut = time.mktime(time.strptime(p["debut"], "%Y-%m-%d %H:%M"))
    fin = time.mktime(time.strptime(p["fin"], "%Y-%m-%d %H:%M"))
    etat = "Prévue" if time.time() < debut else "En cours"
    if time.time() >= fin:
        etat = "Terminée"
    if not passages and time.time() < fin:
        etat = "En attente du premier relevé"
    with open("modele.html", encoding="utf-8-sig") as fichier:
        html = fichier.read()
    html += f'<main><h2>Collecte · {etat}</h2><p>Du {p["debut"]} au {time.strftime("%Y-%m-%d %H:%M",time.localtime(fin))}, toutes les {p["minutes"]} minutes.</p>'
    valides = sum(1 for l in passages.values() if l.get("voiture"))
    html += f'<p>{valides} passages avec données automobiles sur {int((fin-debut-1)//(60*p["minutes"])) + 1} prévus. Les créneaux manqués restent vides.</p>'
    for mode in p["types"]:
        dernier = max((l["instant_"+mode] for l in passages.values() if l.get(mode)), default=0)
        if dernier:
            html += f"<p>Dernier relevé ({mode}) · {time.strftime('%d/%m/%Y à %H h %M', time.localtime(dernier))}</p>"
    contenu, autos = bilan(passages.values(), "voiture", "Voitures", "#19549c")
    html += contenu
    if "velo" in p["types"]:
        contenu, velos = bilan(passages.values(), "velo", "Vélomagg", "#007564")
        html += contenu + "<section><h2>Relais voiture et vélo</h2>" + relais(autos, velos)
        html += "<p>On compare les variations de taux entre deux passages consécutifs (100 intervalles minimum). Une corrélation négative est compatible avec des arrivées en voiture et des départs à vélo. Elle ne prouve pas une correspondance individuelle. Un trajet en tram peut décaler les deux événements.</p></section>"
    html += """<section><h2>Méthode</h2><p>Source · API de Montpellier Méditerranée Métropole, interrogée en direct. Sites ouverts de la commune, mesures de moins de 30 minutes. Occupation = 100 × (capacité − places libres) / capacité. Le taux global pondère par la capacité. Les graphiques donnent le même poids à chaque relevé de site. Plein et vide comptent les relevés à 100 % et 0 %. Deux semaines de vacances ne permettent pas de comparer des mois entiers.</p></section></main></html>"""
    with open("index.html", "w", encoding="utf8") as fichier:
        fichier.write(html)
    return passages


if __name__ == "__main__":
    with open("parametres.json", encoding="utf-8-sig") as fichier:
        actualiser(json.load(fichier))
