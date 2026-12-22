"""Route de recherche commune d'Ostal (contrat version 1), pour la barre de recherche du portail.

    GET /ostal/recherche?q=<texte>&limite=<1 à 50>&mode=simple   avec l'en-tête X-Ostal: 1

Lecture seule des projets d'Ostal Tableau ; n'écoute que 127.0.0.1 ; refuse (403) toute requête qui ne vient
pas de cet ordinateur, dont l'adresse Host n'est pas locale, qui porte un en-tête Origin ou qui n'a pas X-Ostal: 1.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from tableau.stockage import dossier_projets  # noqa: E402

PORT_RECHERCHE = 8520
PORT_APPLI = 8510
HOTES_LOCAUX = {"localhost", "127.0.0.1", "[::1]"}


def _norm(texte: str) -> str:
    t = unicodedata.normalize("NFD", str(texte or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _noms_appareils() -> dict[str, str]:
    try:
        regles = json.loads((RACINE / "tableau" / "regles.json").read_text(encoding="utf-8"))
        return {v["nom"]: k for k, v in regles["appareils"].items()}
    except (OSError, ValueError, KeyError):
        return {}


def chercher(q: str, limite: int = 20, port_appli: int = PORT_APPLI, dossier: Path | None = None) -> tuple[list[dict], bool]:
    mots = [m for m in _norm(q).split() if m]
    if not mots:
        return [], False
    resultats = []

    def correspond(*textes) -> bool:
        tout = _norm(" ".join(str(t) for t in textes if t))
        return all(m in tout for m in mots)

    for f in sorted((dossier or dossier_projets()).glob("*.json")):
        try:
            p = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(p, dict):
            continue
        nom = str(p.get("nom") or f.stem)
        lien = f"http://localhost:{port_appli}/?projet={quote(f.stem)}"
        besoins = [b for b in p.get("besoins") or [] if isinstance(b, dict)]
        reseau = [r for r in p.get("reseau") or [] if isinstance(r, dict)]
        diag = p.get("diagnostic") or {}
        pieces = {str(b.get("Pièce") or "").strip() for b in besoins} | {str(r.get("Pièce") or "").strip() for r in reseau}
        pieces |= {str(x.get("Pièce") or "").strip() for x in p.get("pieces") or [] if isinstance(x, dict)}
        pieces.discard("")
        alim = "triphasé" if p.get("alimentation") == "tri" else "monophasé"
        resume = (f"{len(besoins)} ligne(s) d'appareils, {len(reseau)} pièce(s) réseau, {alim}, "
                  f"abonnement {p.get('abonnement_kva', '?')} kVA")
        if correspond(nom, "projet tableau electrique"):
            resultats.append({"id": f"projet-{f.stem}", "type": "projet", "titre": f"Projet « {nom} »",
                              "extrait": resume, "lien": lien})
        for piece in sorted(pieces):
            if correspond(piece):
                appareils = sorted({str(b.get("Appareil")) for b in besoins if str(b.get("Pièce") or "").strip() == piece})
                extrait = (", ".join(appareils[:6]) or "pièce du réseau multimédia") + f" — projet « {nom} »"
                resultats.append({"id": f"piece-{f.stem}-{piece}", "type": "piece", "titre": piece,
                                  "extrait": extrait, "lien": lien + "&module=plan"})
        vus = set()
        for b in besoins:
            app = str(b.get("Appareil") or "")
            cle = (app, str(b.get("Pièce") or ""))
            if app and cle not in vus and correspond(app, b.get("Pièce")):
                vus.add(cle)
                resultats.append({"id": f"appareil-{f.stem}-{len(vus)}", "type": "appareil",
                                  "titre": f"{app}" + (f" – {b.get('Pièce')}" if b.get("Pièce") else ""),
                                  "extrait": f"Quantité {b.get('Quantité', 1)}, {b.get('Longueur (m)', '?')} m — projet « {nom} »",
                                  "lien": lien + "&module=electricite"})
        if diag and correspond("diagnostic existant", nom):
            resultats.append({"id": f"diag-{f.stem}", "type": "diagnostic", "titre": f"Diagnostic de l'existant – {nom}",
                              "extrait": f"{len(diag.get('circuits') or [])} circuit(s) décrits", "lien": lien + "&module=diagnostic"})
    tronque = len(resultats) > limite
    return resultats[:limite], tronque


class Gestionnaire(BaseHTTPRequestHandler):
    server_version = "OstalTableauRecherche/1"

    def log_message(self, *_a) -> None:      # pas de journal des recherches
        pass

    def _repondre(self, code: int, valeur: dict) -> None:
        corps = json.dumps(valeur, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(corps)

    def _autorise(self) -> bool:
        if self.client_address[0] not in ("127.0.0.1", "::1"):
            return False
        entete = self.headers.get("Host") or ""
        hote = entete.split("]")[0] + "]" if entete.startswith("[") else entete.rsplit(":", 1)[0]
        if hote not in HOTES_LOCAUX:
            return False
        if self.headers.get("Origin") is not None:
            return False
        return self.headers.get("X-Ostal") == "1"

    def do_GET(self) -> None:
        if not self._autorise():
            return self._repondre(403, {"erreur": "interdit"})
        url = urlsplit(self.path)
        if url.path != "/ostal/recherche":
            return self._repondre(404, {"erreur": "inconnu"})
        params = parse_qs(url.query)
        q = (params.get("q") or [""])[0][:200]
        try:
            limite = max(1, min(50, int((params.get("limite") or ["20"])[0])))
        except ValueError:
            limite = 20
        mode = (params.get("mode") or ["simple"])[0]
        if mode != "simple":
            return self._repondre(400, {"erreur": "mode inconnu"})
        resultats, tronque = chercher(q, limite, self.server.port_appli)
        self._repondre(200, {"logiciel": "tableau", "version": 1, "q": q, "tronque": tronque,
                             "capacites": {"extrait_au_clic": False, "ia": False}, "resultats": resultats})

    def do_POST(self) -> None:
        self._repondre(405, {"erreur": "lecture seule"})


def servir(port: int = PORT_RECHERCHE, port_appli: int = PORT_APPLI) -> None:
    serveur = ThreadingHTTPServer(("127.0.0.1", port), Gestionnaire)
    serveur.port_appli = port_appli
    serveur.serve_forever()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ostal_tableau.recherche")
    p.add_argument("--port", type=int, default=int(os.environ.get("PORT_RECHERCHE", PORT_RECHERCHE)))
    p.add_argument("--port-appli", type=int, default=PORT_APPLI)
    a = p.parse_args(argv)
    servir(a.port, a.port_appli)
    return 0


if __name__ == "__main__":
    sys.exit(main())
