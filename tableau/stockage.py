"""Enregistrement des projets, sauvegardes et documents, selon les conventions Ostal.

- Projets de travail : dossier ``projets`` du logiciel.
- Sauvegardes : D:\\Ostal\\Sauvegardes\\Ostal-Tableau (racine réglable par OSTAL_SAUVEGARDE_DISQUE,
  comme pour les autres logiciels Ostal), une copie datée à chaque enregistrement.
- Documents (PDF) : D:\\Ostal\\Documents\\Ostal-Tableau (réglable par OSTAL_DOCUMENTS).
Si le disque D: n'est pas branché, seul le dossier ``projets`` est utilisé.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path

NOM_DOSSIER = "Ostal-Tableau"
GARDER_SAUVEGARDES = 30


def nom_fichier(nom: str) -> str:
    return re.sub(r"[^\w\- ]", "", nom).strip().replace(" ", "_") or "projet"


def dossier_projets() -> Path:
    d = Path(os.environ.get("OSTAL_TABLEAU_PROJETS") or Path(__file__).resolve().parent.parent / "projets")
    d.mkdir(parents=True, exist_ok=True)
    return d


def mettre_a_la_corbeille(nom: str) -> Path:
    """Déplace un projet dans ``projets/corbeille`` (horodaté) : rien n'est effacé, les copies datées sur D: restent."""
    source = dossier_projets() / f"{nom_fichier(nom)}.json"
    if not source.is_file() or source.name == "prix_personnels.json":
        raise ValueError("Projet introuvable.")
    corbeille = dossier_projets() / "corbeille"
    corbeille.mkdir(parents=True, exist_ok=True)
    cible = corbeille / f"{source.stem}_{datetime.now():%Y-%m-%d_%H%M%S}.json"
    source.replace(cible)
    return cible


def dossier_sauvegardes() -> Path | None:
    racine = os.environ.get("OSTAL_SAUVEGARDE_DISQUE")
    if not racine:
        return None
    base = Path(racine)
    return base / NOM_DOSSIER if base.exists() else None


def dossier_documents() -> Path | None:
    racine = os.environ.get("OSTAL_DOCUMENTS")
    if not racine:
        return None
    base = Path(racine)
    return base / NOM_DOSSIER if base.exists() else None


def enregistrer_projet(donnees: dict) -> tuple[Path, Path | None]:
    """Écrit le projet ; renvoie (chemin du projet, chemin de la sauvegarde ou None)."""
    texte = json.dumps(donnees, ensure_ascii=False, indent=2)
    nom = nom_fichier(donnees.get("nom", "projet"))
    chemin = dossier_projets() / f"{nom}.json"
    tmp = chemin.with_suffix(".tmp")
    tmp.write_text(texte, encoding="utf-8")
    tmp.replace(chemin)
    sauvegarde = None
    dossier = dossier_sauvegardes()
    if dossier is not None:
        try:
            dossier.mkdir(parents=True, exist_ok=True)
            sauvegarde = dossier / f"{nom}_{datetime.now():%Y-%m-%d_%H%M%S}.json"
            sauvegarde.write_text(texte, encoding="utf-8")
            anciennes = sorted(dossier.glob(f"{nom}_*.json"))
            for vieux in anciennes[:-GARDER_SAUVEGARDES]:
                vieux.unlink(missing_ok=True)
        except OSError:
            sauvegarde = None
    return chemin, sauvegarde


def signature(nom: str) -> float | None:
    """Date de modification du fichier du projet (None s'il n'existe pas) : sert à voir si un autre
    logiciel (Ostal Plan) l'a changé depuis son ouverture."""
    f = dossier_projets() / f"{nom_fichier(nom)}.json"
    try:
        return f.stat().st_mtime
    except OSError:
        return None


def lister_projets() -> list[Path]:
    return sorted(dossier_projets().glob("*.json"))


def lire_projet(chemin: Path) -> dict:
    return json.loads(Path(chemin).read_text(encoding="utf-8"))


def ranger_document(nom: str, contenu: bytes, suffixe: str = "dossier.pdf") -> Path | None:
    """Copie un document produit (PDF) dans D:\\Ostal\\Documents\\Ostal-Tableau s'il existe."""
    dossier = dossier_documents()
    if dossier is None:
        return None
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        chemin = dossier / f"{nom_fichier(nom)}_{suffixe}"
        chemin.write_bytes(contenu)
        return chemin
    except OSError:
        return None
