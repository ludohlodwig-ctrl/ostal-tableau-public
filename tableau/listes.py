"""Présentation de la liste des appareils : une liste par tableau (maison, puis chaque divisionnaire), et son résumé."""
from __future__ import annotations

import unicodedata

import pandas as pd

NOM_MAISON = "Maison"


def libelle_tableau(nom: str, court: bool = False) -> str:
    """Nom affiché d'un tableau : le principal s'appelle « Maison », un divisionnaire garde son nom."""
    if nom == "Principal":
        return NOM_MAISON if court else f"{NOM_MAISON} (tableau principal)"
    return nom if court else f"{nom} (divisionnaire)"


def _texte(v) -> str:
    t = str(v if v is not None else "").strip()
    return "" if t in ("nan", "None") else t


def _cle(v) -> str:
    """Clé de tri sans accents ni majuscules (« Éclairage » se range avec les « e »)."""
    t = unicodedata.normalize("NFD", _texte(v).lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def repartir_par_tableau(df: pd.DataFrame, tableaux: list[str], tri: str = "piece") -> dict[str, pd.DataFrame]:
    """{tableau: ses lignes}. Une ligne sans tableau, ou d'un tableau qui n'existe plus, va avec le principal (comme
    dans le calcul). ``tri`` = « piece » (pièce puis appareil) ou « circuit » (circuits nommés d'abord, regroupés,
    puis les appareils sur leur propre circuit)."""
    principal = tableaux[0]
    nom = df["Tableau"].astype(str).str.strip() if "Tableau" in df else pd.Series([""] * len(df), index=df.index)
    nom = nom.where(nom.isin(tableaux), principal)
    sortie = {}
    for t in tableaux:
        part = df[nom == t].copy()
        part["Tableau"] = t
        if len(part):
            piece = part.get("Pièce", pd.Series("", index=part.index)).map(_cle)
            app = part.get("Appareil", pd.Series("", index=part.index)).map(_cle)
            if tri == "circuit":
                circ = part.get("Circuit", pd.Series("", index=part.index)).map(_cle)
                cles = pd.DataFrame({"a": (circ == "").astype(int), "c": circ, "b": app, "p": piece})
            else:
                cles = pd.DataFrame({"p": piece, "b": app})
            part = part.loc[cles.sort_values(list(cles.columns), kind="stable").index]
        sortie[t] = part.reset_index(drop=True)
    return sortie


def resume_tableau(part: pd.DataFrame, res=None, depart=None) -> str:
    """Résumé d'une liste : pièces, circuits, et, si le calcul est fourni, protections, rangées et alimentation."""
    pieces = sorted({_texte(p) for p in part.get("Pièce", [])} - {""}, key=_cle)
    noms = {_texte(c).lower() for c in part.get("Circuit", [])} - {""}
    sans_nom = sum(1 for c in part.get("Circuit", []) if not _texte(c))
    morceaux = [f"{len(pieces)} pièce(s) : " + ", ".join(pieces) if pieces else "aucune pièce"]
    if res is not None:
        morceaux.append(f"{len(res.circuits)} circuits, {len(res.differentiels)} différentiels, {res.modules} modules, "
                        f"{res.rangees} rangée(s)")
    else:
        morceaux.append(f"{len(noms) + sans_nom} circuits")
    if depart is not None:
        morceaux.append(f"alimenté depuis la maison : {depart.longueur_m:g} m de câble {depart.section:g} mm² "
                        f"sur un disjoncteur {depart.calibre} A")
    return " · ".join(morceaux)
