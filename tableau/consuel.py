"""Préparer la visite du Consuel : liste des points regardés par l'inspecteur.

Une partie est vérifiée automatiquement à partir du projet (tableaux, contrôle des pièces, réseau) ;
le reste se coche à la main après vérification sur place. Liste indicative, sans valeur officielle.
"""
from __future__ import annotations

from dataclasses import dataclass

from .controle import ResultatControle
from .moteur import Resultat

MAX_DISJONCTEUR = {1.5: 16, 2.5: 20, 4: 25, 6: 32, 10: 40, 16: 63}
TERRE_MAX_OHM = 100


@dataclass
class Point:
    id: str
    categorie: str
    texte: str
    auto: bool | None = None       # True / False : vérifié par le logiciel ; None : à cocher à la main
    detail: str = ""
    conseil: str = ""


MANUELS = [
    ("terre_barrette", "Prise de terre", "Conducteur de terre relié au tableau, barrette de mesure accessible et repérée."),
    ("liaison_principale", "Prise de terre", "Liaison équipotentielle principale : canalisations métalliques (eau, gaz, chauffage) reliées à la terre."),
    ("sdb_liaison", "Salle de bain", "Liaison équipotentielle locale réalisée dans la salle de bain."),
    ("sdb_volumes", "Salle de bain", "Aucune prise ni appareil non autorisé dans les volumes 0, 1 et 2 ; appareils adaptés au volume."),
    ("tableau_reperage", "Tableau", "Chaque disjoncteur et différentiel est repéré (étiquettes)."),
    ("tableau_caches", "Tableau", "Caches et obturateurs en place : aucune partie sous tension accessible."),
    ("tableau_test", "Tableau", "Chaque différentiel déclenche avec son bouton « Test »."),
    ("tableau_reserve", "Tableau", "Coffret avec de la place libre (réserve) et peignes bien serrés."),
    ("parafoudre_zone", "Tableau", "Parafoudre posé si ta commune l'impose (zone de foudroiement, ligne aérienne)."),
    ("prises_terre", "Circuits", "Toutes les prises sont 2P+T avec la terre raccordée ; hauteurs de pose respectées."),
    ("dcl", "Circuits", "Points lumineux au plafond équipés d'une boîte DCL."),
    ("conduits", "Circuits", "Câbles sous conduit ou goulotte, boîtes de dérivation accessibles et fermées, aucun domino à l'air."),
    ("couleurs", "Circuits", "Couleurs des fils respectées (vert/jaune = terre uniquement, bleu = neutre)."),
    ("gtl", "Logement", "Tableau et coffret de communication dans la gaine technique du logement, accès dégagé."),
    ("dossier", "Le jour de la visite", "Dossier imprimé (schéma, circuits, étiquettes) et mesure de terre notée."),
    ("acces", "Le jour de la visite", "Accès libre au tableau, aux combles, à la salle de bain et aux extérieurs ; courant disponible."),
]


def preparer(installation: dict[str, Resultat], controle: ResultatControle | None, reseau,
             valeur_terre: float = 0) -> list[Point]:
    pts: list[Point] = []
    tous = [(n, r) for n, r in installation.items()]
    circuits = [c for _, r in tous for c in r.circuits]
    ids = [d for _, r in tous for d in r.differentiels]

    # ---------- prise de terre
    if valeur_terre <= 0:
        pts.append(Point("terre_valeur", "Prise de terre", "Résistance de la prise de terre mesurée.", False,
                         "Pas encore de mesure saisie.",
                         "Mesure avec un telluromètre (ou par un pro) et note la valeur ci-dessous."))
    else:
        ok = valeur_terre <= TERRE_MAX_OHM
        pts.append(Point("terre_valeur", "Prise de terre", "Résistance de la prise de terre mesurée.", ok,
                         f"{valeur_terre:g} Ω " + ("(bon)" if ok else f"(trop élevée : {TERRE_MAX_OHM} Ω au plus avec des différentiels 30 mA)"),
                         "" if ok else "Améliorer la prise de terre (piquet supplémentaire, boucle à fond de fouille…)."))

    # ---------- tableau
    sans_30 = []
    for n, r in tous:
        for d in r.differentiels:
            if d.sensibilite > 30 and not all(c.appareil == "divisionnaire" for c in d.circuits):
                sans_30 += [c.libelle for c in d.circuits]
    pts.append(Point("id_30", "Tableau", "Tous les circuits sont protégés par un différentiel 30 mA.", not sans_30 and bool(ids),
                     "OK" if not sans_30 else "Sans 30 mA : " + ", ".join(sans_30)))
    principal = installation.get("Principal")
    nb_30 = sum(1 for d in principal.differentiels if d.sensibilite == 30) if principal else 0
    pts.append(Point("id_nombre", "Tableau", "Au moins 2 interrupteurs différentiels 30 mA dans le tableau principal.",
                     nb_30 >= 2, f"{nb_30} différentiel(s) 30 mA"))
    trop = [f"{n} {d.repere}" for n, r in tous for d in r.differentiels if len(d.circuits) > 8]
    pts.append(Point("id_8", "Tableau", "8 circuits au plus par différentiel.", not trop, "OK" if not trop else ", ".join(trop)))
    type_a = {"plaque", "plaque_tri", "lave_linge", "irve_prise", "irve_borne", "irve_borne_tri"}
    mauvais = [c.libelle for _, r in tous for d in r.differentiels for c in d.circuits
               if c.appareil in type_a and d.type == "AC"]
    pts.append(Point("id_type", "Tableau", "Plaque, lave-linge et recharge de véhicule sur un différentiel de type A (ou F, B).",
                     not mauvais, "OK" if not mauvais else ", ".join(mauvais)))
    surprot = [f"{c.libelle} ({c.calibre} A / {c.section:g} mm²)" for c in circuits
               if c.section in MAX_DISJONCTEUR and c.calibre > MAX_DISJONCTEUR[c.section]]
    pts.append(Point("calibres", "Tableau", "Calibre de chaque disjoncteur adapté à la section des fils.", not surprot,
                     "OK" if not surprot else ", ".join(surprot)))

    # ---------- circuits
    chute = [c.libelle for c in circuits if any("Chute de tension" in n and "même en" in n for n in c.notes)]
    pts.append(Point("chute", "Circuits", "Sections suffisantes pour la longueur des câbles (chute de tension).", not chute,
                     "OK" if not chute else ", ".join(chute)))
    nb_ecl = sum(1 for c in installation["Principal"].circuits if c.appareil == "eclairage") if principal else 0
    pts.append(Point("eclairage_2", "Circuits", "Au moins 2 circuits d'éclairage.", nb_ecl >= 2, f"{nb_ecl} circuit(s)"))

    # ---------- logement
    if controle is not None and controle.lignes:
        a_revoir = [l.piece for l in controle.lignes if not l.ok]
        pts.append(Point("pieces", "Logement", "Équipement minimal de chaque pièce (prises, points lumineux).", not a_revoir,
                         "OK" if not a_revoir else "À revoir : " + ", ".join(a_revoir)))
        pts.append(Point("specialises", "Logement", "Circuits spécialisés et circuit de cuisson présents.", not controle.logement,
                         "OK" if not controle.logement else " ".join(controle.logement)))
    else:
        pts.append(Point("pieces", "Logement", "Équipement minimal de chaque pièce (prises, points lumineux).", None,
                         "", "Remplis le module « Pièces et contrôle » pour le vérifier automatiquement."))
    if reseau is not None and reseau.pieces:
        alertes = [a for a in reseau.alertes if "minimum" in a or "Séjour" in a or "pièce" in a.lower()]
        pts.append(Point("rj45", "Logement", "Prises RJ45 en nombre suffisant et coffret de communication.", not alertes,
                         "OK" if not alertes else " ".join(alertes)))

    for ident, cat, texte in MANUELS:
        pts.append(Point(ident, cat, texte, None))
    ordre = {"Prise de terre": 0, "Tableau": 1, "Circuits": 2, "Salle de bain": 3, "Logement": 4, "Le jour de la visite": 5}
    pts.sort(key=lambda p: ordre.get(p.categorie, 9))
    return pts


def avancement(points: list[Point], coches: dict[str, bool]) -> tuple[int, int]:
    """(points validés, total) : un point automatique compte s'il est bon, un point manuel s'il est coché."""
    faits = sum(1 for p in points if (p.auto is True) or (p.auto is None and coches.get(p.id)))
    return faits, len(points)
