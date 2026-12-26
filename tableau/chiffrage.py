"""Chiffrage du chantier : matériel du tableau, appareillage, câbles et réseau, avec des prix modifiables,
plus les gros postes chiffrés sur devis (chauffage, clim, ascenseur…) saisis à la main."""
from __future__ import annotations

import csv
import io
import json
import math
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .moteur import Resultat

CHEMIN_PRIX = Path(__file__).with_name("prix.json")


def charger_prix(chemin_perso: Path | None = None) -> list[dict]:
    """Règles de prix par défaut, avec les prix personnels (fichier JSON {id: prix}) par-dessus."""
    regles = json.loads(CHEMIN_PRIX.read_text(encoding="utf-8"))["regles"]
    if chemin_perso and Path(chemin_perso).exists():
        try:
            perso = json.loads(Path(chemin_perso).read_text(encoding="utf-8"))
            for r in regles:
                if r["id"] in perso:
                    r["prix"] = float(perso[r["id"]])
        except (OSError, ValueError, TypeError):
            pass
    return regles


def enregistrer_prix(chemin_perso: Path, regles: list[dict]) -> None:
    """Ne garde que les prix qui diffèrent des prix par défaut."""
    defaut = {r["id"]: r["prix"] for r in charger_prix()}
    perso = {r["id"]: float(r["prix"]) for r in regles if float(r["prix"]) != float(defaut.get(r["id"], -1))}
    Path(chemin_perso).parent.mkdir(parents=True, exist_ok=True)
    Path(chemin_perso).write_text(json.dumps(perso, ensure_ascii=False, indent=2), encoding="utf-8")


@dataclass
class LigneChiffrage:
    categorie: str
    designation: str
    quantite: float
    unite: str
    prix_unitaire: float
    connu: bool = True

    @property
    def total(self) -> float:
        return round(self.quantite * self.prix_unitaire, 2)


def _correspond(texte: str, mots: list[str]) -> bool:
    t = texte.lower()
    return all(re.search(r"(?<!\w)" + re.escape(m.lower()) + r"(?!\w)", t) for m in mots)


def _prix(texte: str, regles: list[dict]) -> dict | None:
    return next((r for r in regles if _correspond(texte, r["mots"])), None)


def _quantite(q) -> float:
    """« 3 », « ≈ 85 m » → 3, 85."""
    m = re.search(r"[\d.,]+", str(q))
    return float(m.group(0).replace(",", ".")) if m else 0.0


BOITE_DERIVATION = "Boîte de dérivation étanche (combles)"
BORNE = "Borne de connexion 5 entrées (type Wago)"
CONDUCTEURS = 3          # phase, neutre, terre


def bornes_pour(points: int) -> int:
    """Bornes 5 entrées d'une boîte qui reçoit l'arrivée et repart vers ``points`` points, par conducteur.

    Une borne seule prend 5 fils ; chaînées, chaque borne en plus ajoute 3 places (2 entrées servent au pont)."""
    fils = max(1, int(points)) + 1
    return CONDUCTEURS * max(1, math.ceil((fils - 2) / 3))


def _cle(texte) -> str:
    return " ".join(str(texte or "").lower().split())


def lignes_materiel(resultats: list[Resultat], reseau, regles_appareils: dict,
                    boites: list[dict] | None = None) -> list[tuple[str, float]]:
    """Articles à chiffrer (désignation, quantité), à partir des tableaux, des circuits et du réseau.

    ``boites`` : araignées venues d'Ostal Plan, [{"Circuit": nom, "Points": nombre de points desservis}]. Chacune compte
    une boîte de dérivation et ses bornes. Un circuit de prises passé en 4 mm² ou plus en reçoit une aussi (le gros câble
    s'arrête dans la boîte, puis 2,5 mm² vers chaque prise), sauf s'il a déjà son araignée."""
    articles: dict[str, float] = {}
    avec_araignee = set()
    for b in boites or []:
        if not _cle(b.get("Circuit")) or _cle(b.get("Circuit")) == "nan":
            continue
        avec_araignee.add(_cle(b.get("Circuit")))
        try:
            n = int(float(b.get("Points") or 0))
        except (TypeError, ValueError):
            n = 0
        articles[BOITE_DERIVATION] = articles.get(BOITE_DERIVATION, 0) + 1
        articles[BORNE] = articles.get(BORNE, 0) + bornes_pour(n)

    def add(des, q):
        if q:
            articles[des] = articles.get(des, 0) + q

    for k, r in enumerate(resultats):
        for m in r.materiel:
            texte = f"{m['Désignation']} {m.get('Calibre / réf.', '')}".strip()
            add(texte, _quantite(m["Quantité"]))
            if str(m["Quantité"]).startswith("≈"):           # câble : même longueur de gaine
                add("Gaine TPC rouge enterrée + grillage avertisseur" if "U1000" in m["Désignation"] else "Gaine ICTA",
                    _quantite(m["Quantité"]))
        if r.rangees:
            add("Coffret électrique (par rangée)", r.rangees)
            add("Peignes et borniers (par rangée)", r.rangees)
        if r.nom_tableau != "Principal" and r.circuits:
            add("Coffret divisionnaire", 1)
        for c in r.circuits:
            famille = regles_appareils.get(c.appareil, {}).get("famille")
            if c.appareil == "divisionnaire":
                continue
            if famille == "prises":
                add("Prise de courant 16 A 2P+T + boîte", max(1, c.quantite))
                if c.section >= 4 and _cle(c.nom_circuit or c.libelle) not in avec_araignee:
                    add(BOITE_DERIVATION, 1)
                    add(BORNE, bornes_pour(c.quantite))
            elif famille == "eclairage":
                add("Point lumineux (DCL + interrupteur + boîtes)", max(1, c.quantite))
            elif c.calibre >= 32 and not c.triphase:
                add("Sortie de câble 32 A", 1)
            else:
                add("Sortie spécialisée (prise 20 A ou boîte de connexion)", 1)
    if reseau is not None:
        for m in reseau.materiel:
            add(m["Désignation"], _quantite(m["Quantité"]))
    return list(articles.items())


# Gros postes à chiffrer sur devis : proposés vides dans l'onglet Chiffrage (montant à saisir)
POSTES_DEVIS = [
    "Pompe à chaleur air/eau + plancher chauffant",
    "Clim gainable zonée (combles)",
    "Ascenseur / plateforme élévatrice",
    "Plomberie (douche à l'italienne, lavabos, WC)",
    "Volets roulants motorisés",
    "Aspiration centralisée (centrale, tubes, prises)",
    "Photovoltaïque (panneaux, onduleur, routeur, pose)",
    "Récupération d'eau de pluie (cuve enterrée, centrale, terrassement)",
]


def lignes_devis(devis: list[dict] | None) -> list[LigneChiffrage]:
    """``devis`` : [{"Poste": …, "Montant (€)": …}] ; un poste sans montant reste « à saisir »."""
    sortie = []
    for d in devis or []:
        poste = str(d.get("Poste") or "").strip()
        if not poste or poste == "nan":
            continue
        try:
            montant = float(d.get("Montant (€)") or 0)
        except (TypeError, ValueError):
            montant = 0.0
        montant = 0.0 if montant != montant else montant          # NaN d'un tableau vide
        sortie.append(LigneChiffrage("Devis", poste, 1, "forfait", montant, connu=montant > 0))
    return sortie


def chiffrer(resultats: list[Resultat], reseau, regles_appareils: dict, prix: list[dict],
             devis: list[dict] | None = None, boites: list[dict] | None = None) -> list[LigneChiffrage]:
    lignes = []
    for des, q in lignes_materiel(resultats, reseau, regles_appareils, boites):
        regle = _prix(des, prix)
        if regle:
            lignes.append(LigneChiffrage(regle["categorie"], des, q, regle["unite"], float(regle["prix"])))
        else:
            cat = "Réseau" if reseau is not None and any(des == m["Désignation"] for m in reseau.materiel) else "Divers"
            lignes.append(LigneChiffrage(cat, des, q, "", 0.0, connu=False))
    lignes += lignes_devis(devis)
    ordre = {"Tableau": 0, "Câbles": 1, "Appareillage": 2, "Réseau": 3, "Divers": 4, "Devis": 5}
    lignes.sort(key=lambda l: (ordre.get(l.categorie, 9), l.designation))
    return lignes


def totaux(lignes: list[LigneChiffrage]) -> dict[str, float]:
    t: dict[str, float] = {}
    for l in lignes:
        t[l.categorie] = round(t.get(l.categorie, 0) + l.total, 2)
    t["Total"] = round(sum(l.total for l in lignes), 2)
    return t


def euros(v: float) -> str:
    return f"{v:,.2f} €".replace(",", " ").replace(".", ",")


def csv_courses(lignes: list[LigneChiffrage]) -> bytes:
    sortie = io.StringIO()
    w = csv.writer(sortie, delimiter=";")
    w.writerow(["Catégorie", "Article", "Quantité", "Unité", "Prix unitaire (€)", "Total (€)", "Acheté"])
    for l in lignes:
        w.writerow([l.categorie, l.designation, f"{l.quantite:g}".replace(".", ","), l.unite,
                    f"{l.prix_unitaire:.2f}".replace(".", ","), f"{l.total:.2f}".replace(".", ","), ""])
    w.writerow([])
    w.writerow(["", "TOTAL", "", "", "", f"{totaux(lignes)['Total']:.2f}".replace(".", ","), ""])
    return sortie.getvalue().encode("utf-8-sig")


def csv_budget(nom: str, lignes: list[LigneChiffrage]) -> bytes:
    """Une ligne par catégorie, à reporter dans Ostal Budget (catégorie Logement)."""
    sortie = io.StringIO()
    w = csv.writer(sortie, delimiter=";")
    w.writerow(["Date", "Libellé", "Catégorie", "Montant (€)", "Notes"])
    for cat, v in totaux(lignes).items():
        if cat != "Total" and v:
            w.writerow([date.today().isoformat(), f"Chantier {nom} – {cat.lower()}", "Logement",
                        f"{v:.2f}".replace(".", ","), "Chiffrage Bordéo Tableau (prévisionnel)"])
    return sortie.getvalue().encode("utf-8-sig")
