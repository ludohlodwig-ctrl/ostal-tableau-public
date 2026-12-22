"""Contrôle pièce par pièce : l'équipement prévu atteint-il le minimum de la norme ?

Les pièces sont déclarées une fois pour le projet (nom, type, surface) ; les prises et points lumineux
sont comptés à partir des circuits du module Électricité dont la colonne « Pièce » porte le même nom.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .moteur import Resultat


@dataclass
class PieceDeclaree:
    nom: str
    type: str = "Autre"
    surface: float = 0


@dataclass
class LigneControle:
    piece: str
    type: str
    surface: float
    prises: int
    prises_min: int
    points: int
    points_min: int
    ok: bool
    remarques: list[str] = field(default_factory=list)


@dataclass
class ResultatControle:
    lignes: list[LigneControle]
    logement: list[str]              # remarques à l'échelle du logement
    non_declarees: list[str]         # pièces des circuits absentes de la liste des pièces

    @property
    def nb_problemes(self) -> int:
        return sum(1 for l in self.lignes if not l.ok) + len(self.logement)


def _cle(nom: str) -> str:
    return " ".join((nom or "").lower().split())


def _minimums(regle: dict, surface: float) -> tuple[int, int, int, list[str]]:
    """(prises mini, dont plan de travail, points mini, remarques)."""
    rem = []
    prises = regle.get("prises", 0)
    plan = regle.get("prises_plan", 0)
    if "seuil_grande_m2" in regle and surface >= regle["seuil_grande_m2"]:
        prises = regle.get("prises_grande", prises)
    if "par_tranche_m2" in regle and surface > regle.get("seuil_base_m2", 0):
        # 1 prise de plus par tranche de 4 m² commencée au-delà du seuil (lecture prudente)
        prises += math.ceil((surface - regle["seuil_base_m2"]) / regle["par_tranche_m2"])
    if "seuil_petite_m2" in regle and surface and surface <= regle["seuil_petite_m2"]:
        prises, plan = regle.get("prises_petite", prises), 0
    if "seuil_min_m2" in regle and surface and surface <= regle["seuil_min_m2"]:
        prises = 0
    if not surface and ("seuil_grande_m2" in regle or "par_tranche_m2" in regle or "seuil_petite_m2" in regle or "seuil_min_m2" in regle):
        rem.append("surface non indiquée : minimum calculé pour une pièce de taille courante")
    return prises, plan, regle.get("points", 0), rem


def controler(pieces: list[PieceDeclaree], resultats: list[Resultat], regles: dict) -> ResultatControle:
    mins = regles.get("minimums_pieces", {})
    apps = regles["appareils"]
    prises: dict[str, int] = {}
    plan: dict[str, int] = {}
    points: dict[str, int] = {}
    noms_circuits: dict[str, str] = {}
    tous = [c for r in resultats for c in r.circuits]
    for c in tous:
        if c.appareil == "divisionnaire":
            continue
        famille = apps.get(c.appareil, {}).get("famille")
        for piece, nombre in c.par_piece():
            k = _cle(piece)
            if not k:
                continue
            noms_circuits.setdefault(k, piece.strip())
            if famille == "prises":
                prises[k] = prises.get(k, 0) + max(1, nombre)
                if c.appareil == "prises_cuisine":
                    plan[k] = plan.get(k, 0) + max(1, nombre)
            elif famille == "eclairage":
                points[k] = points.get(k, 0) + max(1, nombre)

    lignes = []
    declarees = set()
    for p in pieces:
        if not p.nom.strip():
            continue
        k = _cle(p.nom)
        declarees.add(k)
        regle = mins.get(p.type) or mins.get("Autre", {})
        p_min, plan_min, pts_min, rem = _minimums(regle, p.surface)
        nb_p, nb_plan, nb_pts = prises.get(k, 0), plan.get(k, 0), points.get(k, 0)
        ok = True
        if nb_p < p_min:
            ok = False
            rem.append(f"manque {p_min - nb_p} prise(s)")
        if plan_min and nb_plan < plan_min:
            ok = False
            rem.append(f"{nb_plan} prise(s) de plan de travail sur {plan_min} demandées (appareil « Prises plan de travail cuisine »)")
        if nb_pts < pts_min:
            ok = False
            rem.append("aucun point lumineux" if nb_pts == 0 else f"manque {pts_min - nb_pts} point(s) lumineux")
        if regle.get("note"):
            rem.append(regle["note"])
        lignes.append(LigneControle(p.nom.strip(), p.type, p.surface, nb_p, p_min, nb_pts, pts_min, ok, rem))

    logement = []
    spe = regles.get("specialises_logement", {})
    if tous:
        nb_spe = sum(1 for c in tous if c.appareil in spe.get("appareils", []))
        if nb_spe < spe.get("minimum", 0):
            logement.append(f"{nb_spe} circuit(s) spécialisé(s) (four, lave-linge, lave-vaisselle…) : la norme en demande au moins "
                            f"{spe.get('minimum')} dans un logement.")
        if not any(c.appareil in spe.get("cuisson", []) for c in tous):
            logement.append("Aucun circuit de cuisson (plaque / cuisinière) : la norme demande un circuit dédié 32 A "
                            "(ou 20 A en triphasé), même si l'appareil n'est pas encore installé.")
    non_declarees = sorted(v for k, v in noms_circuits.items() if k not in declarees)
    return ResultatControle(lignes, logement, non_declarees)
