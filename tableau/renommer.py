"""Renommer une pièce dans tout le projet (électricité, réseau, pièces, diagnostic, positions du plan)."""
from __future__ import annotations

import pandas as pd


def cle(nom) -> str:
    return " ".join(str(nom or "").lower().split())


def renommer_colonne(df: pd.DataFrame, ancien: str, nouveau: str, colonne: str = "Pièce") -> tuple[pd.DataFrame, int]:
    """Remplace le nom (sans tenir compte des majuscules ni des espaces en trop) ; renvoie (df, nombre de lignes)."""
    if df is None or colonne not in df.columns or df.empty:
        return df, 0
    masque = df[colonne].map(cle) == cle(ancien)
    df = df.copy()
    df.loc[masque, colonne] = nouveau
    return df, int(masque.sum())


def renommer_positions(positions: dict, ancien: str, nouveau: str) -> dict:
    """Les identifiants de symboles commencent par « pièce| » (voir plan.identifiants)."""
    a, n = cle(ancien) + "|", cle(nouveau) + "|"
    return {(n + k[len(a):] if k.startswith(a) else k): v for k, v in (positions or {}).items()}


def renommer_projet(etat: dict, ancien: str, nouveau: str) -> tuple[dict, dict]:
    """``etat`` : {"besoins", "reseau", "pieces", "diag_circuits": DataFrame, "positions": dict}.
    Renvoie (nouvel état, nombre de lignes changées par rubrique). Si le nouveau nom existe déjà dans la
    liste des pièces, les deux pièces sont fusionnées (la première fiche est gardée)."""
    nouveau = " ".join(str(nouveau).split())
    if not nouveau or cle(nouveau) == cle(ancien) and nouveau == ancien:
        return etat, {}
    sortie, compte = dict(etat), {}
    for rubrique in ("besoins", "reseau", "pieces", "diag_circuits"):
        if rubrique in etat:
            sortie[rubrique], compte[rubrique] = renommer_colonne(etat[rubrique], ancien, nouveau)
    pieces = sortie.get("pieces")
    if pieces is not None and not pieces.empty and "Pièce" in pieces.columns:
        sortie["pieces"] = pieces[~pieces["Pièce"].map(cle).duplicated()].reset_index(drop=True)
    if "positions" in etat:
        sortie["positions"] = renommer_positions(etat["positions"], ancien, nouveau)
    return sortie, compte
