"""Module réseau multimédia d'Ostal Tableau.

À partir des pièces et des prises voulues, il déduit :
  - le contrôle du nombre minimal de prises RJ45,
  - la composition du coffret de communication (DTI, bandeau, switch, répartiteur TV…),
  - la liste du matériel (prises, connecteurs, cordons, câble),
  - le schéma en étoile (SVG),
  - les alertes.
Toutes les valeurs viennent de reseau.json.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, asdict
from html import escape
from pathlib import Path

CHEMIN_REGLES_RESEAU = Path(__file__).with_name("reseau.json")


def charger_regles_reseau(chemin: Path | str = CHEMIN_REGLES_RESEAU) -> dict:
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


@dataclass
class PieceReseau:
    nom: str
    type: str = "Autre"
    rj45: int = 1              # prises RJ45 « données » (PC, console, TV box…)
    tv: int = 0                # prises dédiées à la télévision (TNT/satellite sur RJ45)
    poe: int = 0               # appareils alimentés par le câble (caméra, borne Wi-Fi)
    longueur_m: float = 15
    batiment_separe: bool = False   # pièce d'un autre bâtiment (atelier, garage séparé) : desservie par une liaison et un switch local


@dataclass
class OptionsReseau:
    grade: str = "2TV"
    fibre: bool = True                 # arrivée fibre → DTIo
    cuivre: bool = False               # arrivée cuivre (ADSL) → DTI RJ45
    tv_par_rj45: bool = True           # TNT / satellite distribués sur le réseau RJ45
    parafoudre_electrique: bool = False
    code_rj45: str = "B"               # code de couleurs des prises et du bandeau : T568A ou T568B (les deux se valent)
    liaison_batiment: str = "fibre"    # liaison vers un bâtiment séparé : "cuivre", "fibre" ou "wifi"
    longueur_liaison_m: float = 0      # coffret → switch du bâtiment séparé ; 0 = la plus courte longueur de ses pièces


@dataclass
class ResultatReseau:
    pieces: list[PieceReseau]
    options: OptionsReseau
    ports_total: int
    ports_switch: int
    taille_switch: int
    poe: int
    sorties_tv: int
    materiel: list[dict]
    coffret: list[str]
    alertes: list[str] = field(default_factory=list)
    conseils: list[str] = field(default_factory=list)
    bandeau: int = 0                    # connecteurs RJ45 du bandeau de brassage
    liaison: dict | None = None         # bâtiment séparé : type, longueur, switch local (None s'il n'y en a pas)


def _premier_sup(valeur: int, tailles: list[int]) -> int | None:
    return next((t for t in tailles if t >= valeur), None)


def calculer_reseau(pieces: list[PieceReseau], options: OptionsReseau, regles: dict | None = None) -> ResultatReseau:
    regles = regles or charger_regles_reseau()
    alertes: list[str] = []
    conseils: list[str] = list(regles["notes"])
    g = regles["grades"].get(options.grade)
    if g is None:
        alertes.append(f"Grade « {options.grade} » inconnu, grade {regles['grade_minimum']} utilisé.")
        options.grade = regles["grade_minimum"]
        g = regles["grades"][options.grade]

    types = regles["types_pieces"]
    pieces = [p for p in pieces if p.nom or p.rj45 or p.tv or p.poe]

    # ---------- contrôle du minimum réglementaire
    principales = [p for p in pieces if types.get(p.type, {}).get("principale")]
    sejours = [p for p in pieces if p.type == "Séjour"]
    nb_principales = len(principales)
    if not sejours:
        alertes.append("Aucune pièce de type « Séjour » : la norme demande au moins 2 prises RJ45 côte à côte dans le séjour.")
    else:
        max_sejour = max(p.rj45 + p.tv for p in sejours)
        if max_sejour < regles["min_sejour"]:
            alertes.append(f"Séjour : {max_sejour} prise(s) RJ45, minimum {regles['min_sejour']} côte à côte.")
    regle = next(r for r in regles["min_par_nb_pieces"] if nb_principales <= r["pieces_max"])
    autres_equipees = sum(1 for p in principales if p.type != "Séjour" and (p.rj45 + p.tv) >= 1)
    if autres_equipees < regle["autres_pieces"]:
        alertes.append(f"{nb_principales} pièces principales : il faut au moins une prise RJ45 dans "
                       f"{regle['autres_pieces']} autre(s) pièce(s) que le séjour (actuellement {autres_equipees}).")
    sans_prise = [p.nom for p in principales if (p.rj45 + p.tv) == 0]
    if sans_prise:
        conseils.append("Conseillé : au moins une prise RJ45 par pièce principale (manque : " + ", ".join(sans_prise) + ").")

    # ---------- longueurs
    for p in pieces:
        if p.longueur_m > regles["longueur_max_m"]:
            alertes.append(f"{p.nom} : {p.longueur_m:g} m > {regles['longueur_max_m']} m (limite d'un lien Ethernet) "
                           f"→ rapprocher le coffret ou ajouter un switch intermédiaire.")

    # ---------- bâtiment séparé : une liaison jusqu'à un switch local, ses prises partent de ce switch
    annexe = [p for p in pieces if p.batiment_separe and (p.rj45 + p.tv + p.poe) > 0]
    maison = [p for p in pieces if p not in annexe]
    liaison = None
    if annexe:
        sortes = regles["liaisons_batiment"]
        if options.liaison_batiment not in sortes:
            alertes.append(f"Liaison « {options.liaison_batiment} » inconnue : fibre optique utilisée.")
            options.liaison_batiment = "fibre"
        sorte = sortes[options.liaison_batiment]
        lg_liaison = options.longueur_liaison_m or min(p.longueur_m for p in annexe)
        a_rj45, a_tv, a_poe = (sum(p.rj45 for p in annexe), sum(p.tv for p in annexe), sum(p.poe for p in annexe))
        ports_local = a_rj45 + a_poe + 1                          # + 1 : la liaison qui arrive du coffret
        taille_local = _premier_sup(ports_local, regles["tailles_switch"]) or regles["tailles_switch"][-1]
        liaison = {"type": options.liaison_batiment, "nom": sorte["nom"], "longueur_m": lg_liaison,
                   "pieces": [p.nom for p in annexe], "switch_ports": taille_local, "poe": a_poe}
        conseils += regles["notes_batiment"]
        if options.liaison_batiment == "cuivre":
            if lg_liaison > regles["longueur_max_m"]:
                alertes.append(f"Liaison vers le bâtiment séparé : {lg_liaison:g} m > {regles['longueur_max_m']} m en Ethernet "
                               f"→ fibre optique ou pont Wi-Fi.")
            conseils.append("Liaison en cuivre entre deux bâtiments : un parafoudre RJ45 à chaque bout (surtensions d'orage, terres "
                            "différentes) ; la fibre optique évite ces deux soucis.")
        elif options.liaison_batiment == "wifi":
            conseils.append("Pont Wi-Fi : les deux antennes doivent se voir (pas de mur ni d'arbre entre elles) ; chacune est "
                            "alimentée par son câble RJ45 (PoE) depuis le switch de son bâtiment.")
        if a_tv:
            alertes.append(f"{a_tv} prise(s) TV dans le bâtiment séparé : la TV sur RJ45 ne passe pas par la liaison et le switch "
                           f"→ antenne ou câble coaxial à part, ou box TV par internet sur une prise RJ45.")

    # ---------- comptage des ports
    nb_rj45 = sum(p.rj45 for p in maison)
    nb_tv = sum(p.tv for p in maison)
    nb_poe = sum(p.poe for p in maison)
    port_liaison = 1 if liaison else 0                            # câble ou équipement de la liaison, au switch du coffret
    bandeau_liaison = 1 if liaison and liaison["type"] == "cuivre" else 0   # câble Ethernet enterré : arrive sur le bandeau
    ports_total = max(nb_rj45 + nb_tv + nb_poe + bandeau_liaison, regles["min_rj45_coffret"])
    if nb_rj45 + nb_tv + nb_poe + bandeau_liaison < regles["min_rj45_coffret"]:
        conseils.append(f"Le coffret doit comporter au minimum {regles['min_rj45_coffret']} connecteurs RJ45, même si moins de prises sont câblées.")

    # Ports de switch : prises données + appareils PoE + 1 liaison vers la box (+ 1 vers le bâtiment séparé)
    ports_switch = nb_rj45 + nb_poe + 1 + port_liaison
    taille_switch = _premier_sup(ports_switch, regles["tailles_switch"])
    if taille_switch is None:
        taille_switch = regles["tailles_switch"][-1]
        alertes.append(f"{ports_switch} ports nécessaires : au-delà de {taille_switch}, prévoir deux switchs ou une baie.")

    sorties_tv = 0
    if nb_tv:
        if options.tv_par_rj45:
            sorties_tv = _premier_sup(nb_tv, regles["sorties_repartiteur_tv"]) or regles["sorties_repartiteur_tv"][-1]
            if nb_tv > regles["sorties_repartiteur_tv"][-1]:
                alertes.append(f"{nb_tv} prises TV : au-delà de {sorties_tv}, prévoir un second répartiteur.")
        else:
            alertes.append("Télévision non distribuée sur le RJ45 : il faut un réseau coaxial séparé (câble coaxial + répartiteur coaxial).")

    if options.parafoudre_electrique and options.cuivre:
        alertes.append("Parafoudre sur le tableau électrique + arrivée cuivre : le parafoudre téléphonique est obligatoire.")
    if not options.fibre and not options.cuivre:
        alertes.append("Aucune arrivée opérateur cochée (fibre ou cuivre).")

    # ---------- composition du coffret
    coffret = []
    if options.fibre:
        coffret.append("DTIo – arrivée fibre optique")
    if options.cuivre:
        coffret.append("DTI RJ45 – arrivée cuivre (téléphone / ADSL)")
    nb_bandeau = math.ceil(ports_total / regles["taille_bandeau"]) * regles["taille_bandeau"]
    coffret.append(f"Bandeau de brassage {nb_bandeau} connecteurs RJ45 {options.grade}")
    coffret.append("Emplacement pour la box opérateur")
    coffret.append(f"Switch {taille_switch} ports {g['debit']}" + (f" dont {nb_poe} PoE minimum" if nb_poe else ""))
    if sorties_tv:
        coffret.append(f"Amplificateur-répartiteur TV {sorties_tv} sorties RJ45 (TNT/satellite)")
    if liaison:
        coffret.append(f"Départ vers le bâtiment séparé : {liaison['nom'].lower()}, ≈ {liaison['longueur_m']:g} m")
    coffret.append("Prises de courant dans le coffret (box + switch)")
    if options.parafoudre_electrique and options.cuivre:
        coffret.append("Parafoudre téléphonique")

    # ---------- matériel
    def ligne(des, qte, note=""):
        return {"Désignation": des, "Quantité": str(qte), "Remarque": note}

    nb_prises_murales = nb_rj45 + nb_tv + nb_poe
    lg = sum(p.longueur_m * (p.rj45 + p.tv + p.poe) for p in maison)
    if liaison:   # prises du bâtiment séparé : câble intérieur depuis son switch (longueur moins la liaison)
        lg += sum(max(p.longueur_m - liaison["longueur_m"], regles["longueur_interieure_min_m"]) * (p.rj45 + p.tv + p.poe)
                  for p in annexe)
        nb_prises_murales += sum(p.rj45 + p.tv + p.poe for p in annexe)
    lg_marge = lg * (1 + regles["marge_cable_pct"] / 100)
    couronnes = math.ceil(lg_marge / regles["taille_couronne_m"]) if lg_marge else 0

    a_prises = sum(p.rj45 + p.tv for p in annexe) if liaison else 0
    a_poe_n = sum(p.poe for p in annexe) if liaison else 0
    materiel = [
        ligne(f"Coffret de communication {options.grade}", 1, f"capacité ≥ {nb_bandeau} RJ45 + emplacement box"),
        ligne(g["prise"], nb_rj45 + nb_tv + a_prises, "prises murales"),
    ]
    if nb_poe + a_poe_n:
        materiel.append(ligne(g["prise"] + " (appareils PoE : caméra, borne Wi-Fi)", nb_poe + a_poe_n, "ou connecteur RJ45 mâle direct"))
    materiel += [
        ligne(g["connecteur"], nb_bandeau, "côté coffret"),
        ligne(f"Switch {taille_switch} ports {g['debit']}" + (" PoE" if nb_poe else ""), 1),
        ligne(g["cordon"], nb_rj45 + nb_poe + 1, "brassage switch ↔ bandeau + box"),
    ]
    if sorties_tv:
        materiel.append(ligne(f"Amplificateur-répartiteur TV {sorties_tv} sorties", 1))
        materiel.append(ligne(g["cordon"], nb_tv, "brassage répartiteur TV ↔ bandeau"))
    if options.fibre:
        materiel.append(ligne("DTIo (souvent fourni par l'opérateur)", 1))
    if options.cuivre:
        materiel.append(ligne("DTI RJ45", 1))
    if options.parafoudre_electrique and options.cuivre:
        materiel.append(ligne("Parafoudre téléphonique", 1))
    if nb_prises_murales:
        materiel.append(ligne(g["cable"], f"≈ {lg_marge:.0f} m", f"{couronnes} couronne(s) de {regles['taille_couronne_m']} m"))
    if liaison:
        marge = 1 + regles["marge_cable_pct"] / 100
        sorte = regles["liaisons_batiment"][liaison["type"]]
        if sorte["cable"]:
            materiel.append(ligne(sorte["cable"].format(grade=options.grade), f"≈ {liaison['longueur_m'] * marge:.0f} m",
                                  "liaison coffret → bâtiment séparé, d'un seul tenant"))
        if liaison["type"] == "fibre":
            materiel.append(ligne("Convertisseur fibre ↔ RJ45 (ou switch avec port SFP)", 2, "un à chaque bout de la fibre"))
        elif liaison["type"] == "cuivre":
            materiel.append(ligne(g["connecteur"], 1, "arrivée de la liaison dans le bâtiment séparé"))
            materiel.append(ligne("Parafoudre RJ45 Ethernet", 2, "un à chaque bout de la liaison"))
        else:
            materiel.append(ligne("Pont Wi-Fi extérieur (paire d'antennes PoE)", 1, "les deux antennes en vue directe"))
        if sorte["gaine"]:
            materiel.append(ligne("Gaine TPC verte enterrée (télécom) + grillage avertisseur vert", f"≈ {liaison['longueur_m'] * marge:.0f} m",
                                  "vers le bâtiment séparé, à part de la gaine rouge électrique"))
        materiel.append(ligne(f"Switch {liaison['switch_ports']} ports {g['debit']}" + (" PoE" if liaison["poe"] else "")
                              + " (bâtiment séparé)", 1, "posé près d'une prise de courant du bâtiment"))
        materiel.append(ligne(g["cordon"], a_prises + a_poe_n + 1, "brassage du switch du bâtiment séparé"))
    lg_ext = sum(p.longueur_m * (p.rj45 + p.tv + p.poe) for p in maison if p.type == "Extérieur")
    if lg_ext:
        materiel.append(ligne("Gaine TPC verte enterrée (télécom) + grillage avertisseur vert",
                              f"≈ {lg_ext * (1 + regles['marge_cable_pct'] / 100):.0f} m",
                              "jardin : câble réseau pour l'extérieur (gaine PE), séparé des câbles électriques"))

    return ResultatReseau(pieces=pieces, options=options, ports_total=ports_total, ports_switch=ports_switch,
                          taille_switch=taille_switch, poe=nb_poe, sorties_tv=sorties_tv,
                          materiel=materiel, coffret=coffret, alertes=alertes, conseils=conseils, bandeau=nb_bandeau,
                          liaison=liaison)


# ---------------------------------------------------------------- schéma en étoile

def _txt(x, y, s, taille=12, poids="normal", ancre="start", couleur="#222"):
    return (f'<text x="{x}" y="{y}" font-family="Segoe UI, Arial, sans-serif" font-size="{taille}" '
            f'font-weight="{poids}" text-anchor="{ancre}" fill="{couleur}">{escape(str(s))}</text>')


def generer_svg_reseau(res: ResultatReseau, titre: str = "Réseau multimédia") -> str:
    coul = "#2a8a6e"
    pieces = [p for p in res.pieces if (p.rj45 + p.tv + p.poe) > 0]
    par_ligne = 4
    larg_case, haut_case, gap = 210, 92, 20
    n_lignes = max(1, math.ceil(len(pieces) / par_ligne))
    largeur = max(2 * 30 + par_ligne * larg_case + (par_ligne - 1) * gap, 600)
    h_coffret = 40 + 20 * len(res.coffret)
    y_bus = 60 + h_coffret + 30
    hauteur = y_bus + 40 + n_lignes * (haut_case + 40) + 40

    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{largeur}" height="{hauteur}" viewBox="0 0 {largeur} {hauteur}">',
         f'<rect width="{largeur}" height="{hauteur}" fill="#fff"/>',
         _txt(30, 24, titre, 16, "bold")]

    # Coffret
    xc = largeur / 2
    lc = 480
    p.append(f'<rect x="{xc - lc / 2}" y="50" width="{lc}" height="{h_coffret}" rx="8" fill="{coul}" fill-opacity="0.08" stroke="{coul}" stroke-width="2"/>')
    p.append(_txt(xc, 72, f"Coffret de communication – {res.options.grade}", 13, "bold", "middle", coul))
    for k, item in enumerate(res.coffret):
        texte = item if len(item) <= 62 else item[:61] + "…"
        p.append(_txt(xc - lc / 2 + 16, 94 + 20 * k, "• " + texte, 11))
    p.append(f'<line x1="{xc}" y1="{50 + h_coffret}" x2="{xc}" y2="{y_bus}" stroke="{coul}" stroke-width="2"/>')

    if not pieces:
        p.append(_txt(xc, y_bus + 40, "Aucune prise : ajoute des pièces.", 13, ancre="middle", couleur="#888"))
        p.append("</svg>")
        return "\n".join(p)

    total_larg = min(len(pieces), par_ligne) * larg_case + (min(len(pieces), par_ligne) - 1) * gap
    x_debut = (largeur - total_larg) / 2
    centres = [x_debut + (i % par_ligne) * (larg_case + gap) + larg_case / 2 for i in range(len(pieces))]
    x_tronc = x_debut - 12
    y_lignes = [y_bus + 40 + l * (haut_case + 40) for l in range(n_lignes)]

    # Bus principal + tronc vertical à gauche qui descend vers chaque rangée
    p.append(f'<line x1="{x_tronc}" y1="{y_bus}" x2="{max(centres[:par_ligne] + [xc])}" y2="{y_bus}" stroke="{coul}" stroke-width="2"/>')
    if n_lignes > 1:
        p.append(f'<line x1="{x_tronc}" y1="{y_bus}" x2="{x_tronc}" y2="{y_lignes[-1] - 20}" stroke="{coul}" stroke-width="2"/>')
    for l in range(1, n_lignes):
        dernier = centres[min(len(pieces), (l + 1) * par_ligne) - 1]
        p.append(f'<line x1="{x_tronc}" y1="{y_lignes[l] - 20}" x2="{dernier}" y2="{y_lignes[l] - 20}" stroke="{coul}" stroke-width="2"/>')

    for i, pc in enumerate(pieces):
        ligne_i = i // par_ligne
        cx = centres[i]
        y = y_lignes[ligne_i]
        y_depart = y_bus if ligne_i == 0 else y - 20
        n_cables = pc.rj45 + pc.tv + pc.poe
        p.append(f'<line x1="{cx}" y1="{y_depart}" x2="{cx}" y2="{y}" stroke="{coul}" stroke-width="{1 + min(n_cables, 4)}" stroke-opacity="0.6"/>')
        p.append(f'<rect x="{cx - larg_case / 2}" y="{y}" width="{larg_case}" height="{haut_case}" rx="6" fill="#fff" stroke="#333"/>')
        nom = pc.nom if len(pc.nom) <= 24 else pc.nom[:23] + "…"
        p.append(_txt(cx, y + 20, nom, 12, "bold", "middle"))
        p.append(_txt(cx, y + 38, ("Bâtiment séparé – " if pc.batiment_separe and res.liaison else f"{pc.type} – ")
                      + f"{n_cables} câble(s) – {pc.longueur_m:g} m", 10, ancre="middle", couleur="#666"))
        details = []
        if pc.rj45:
            details.append(f"{pc.rj45} RJ45")
        if pc.tv:
            details.append(f"{pc.tv} TV")
        if pc.poe:
            details.append(f"{pc.poe} PoE")
        p.append(_txt(cx, y + 60, " + ".join(details), 12, ancre="middle", couleur=coul))
        if pc.longueur_m > 90:
            p.append(_txt(cx, y + 80, "⚠ longueur > 90 m", 11, "bold", "middle", "#c0392b"))
    p.append(_txt(largeur - 30, hauteur - 14, "Prototype Bordéo Tableau – à faire valider", 10, ancre="end", couleur="#999"))
    p.append("</svg>")
    return "\n".join(p)


def piece_depuis_dict(d: dict) -> PieceReseau:
    champs = {k: d[k] for k in PieceReseau.__dataclass_fields__ if k in d and d[k] is not None}
    return PieceReseau(**champs)


def piece_vers_dict(p: PieceReseau) -> dict:
    return asdict(p)
