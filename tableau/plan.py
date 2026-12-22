"""Plan de repérage des pièces : prises, éclairages, appareils et prises réseau, pièce par pièce.

Ce n'est pas un plan d'architecte : chaque pièce est un rectangle (proportionnel à sa surface si elle
est indiquée) dans lequel sont posés les symboles, avec le numéro du circuit qui les alimente.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from html import escape

from .moteur import Resultat

POLICE = 'font-family="Segoe UI, Arial, sans-serif"'
TYPES_COULEURS = {"AC": "#4a7bd0", "A": "#d08a2c", "F": "#8a4fc4", "B": "#c0392b"}
COUL_RESEAU = "#2a8a6e"
PAS = 34                     # taille d'une case de symbole (px)
LARG_MAX = 1100


@dataclass
class Symbole:
    genre: str               # prise, lumiere, appareil, rj45, tv, poe
    etiquette: str = ""      # numéro de circuit ou texte
    texte: str = ""          # nom court pour un appareil
    couleur: str = "#333"


@dataclass
class Piece:
    nom: str
    symboles: list[Symbole] = field(default_factory=list)
    surface: float = 0


def _cle(nom: str) -> str:
    return " ".join((nom or "").lower().split())


def pieces_du_projet(res: Resultat | None, regles: dict, reseau=None) -> list[Piece]:
    pieces: dict[str, Piece] = {}

    def piece(nom: str) -> Piece:
        nom = nom.strip() or "Sans pièce"
        k = _cle(nom)
        if k not in pieces:
            pieces[k] = Piece(nom)
        return pieces[k]

    if res is not None:
        type_par_circuit = {c.numero: d.type for d in res.differentiels for c in d.circuits}
        for c in res.circuits:
            ap = regles["appareils"].get(c.appareil, {})
            coul = TYPES_COULEURS.get(type_par_circuit.get(c.numero, "AC"), "#333")
            famille = ap.get("famille")
            for nom_piece, nombre in c.par_piece():
                pc = piece(nom_piece)
                if famille == "eclairage":
                    pc.symboles += [Symbole("lumiere", f"C{c.numero}", couleur=coul) for _ in range(max(1, nombre))]
                elif famille == "prises":
                    pc.symboles += [Symbole("prise", f"C{c.numero}", couleur=coul) for _ in range(max(1, nombre))]
                else:
                    pc.symboles.append(Symbole("appareil", f"C{c.numero}", ap.get("court") or ap.get("nom", "?"), coul))
    if reseau is not None:
        for p in reseau.pieces:
            pc = piece(p.nom)
            pc.symboles += [Symbole("rj45", "RJ45", couleur=COUL_RESEAU) for _ in range(p.rj45)]
            pc.symboles += [Symbole("tv", "TV", couleur=COUL_RESEAU) for _ in range(p.tv)]
            pc.symboles += [Symbole("poe", "PoE", couleur=COUL_RESEAU) for _ in range(p.poe)]
    return list(pieces.values())


def _largeur_symbole(s: Symbole) -> int:
    if s.genre == "appareil":
        return max(PAS, 12 + 7 * len(s.texte))
    return PAS


def _dessiner_symbole(s: Symbole, x: float, y: float) -> list[str]:
    """(x, y) = coin haut-gauche de la case."""
    w = _largeur_symbole(s)
    cx, cy = x + w / 2, y + 12
    c = s.couleur
    out = []
    if s.genre == "prise":
        out += [f'<circle cx="{cx}" cy="{cy}" r="9" fill="#fff" stroke="{c}" stroke-width="1.6"/>',
                f'<circle cx="{cx - 3.5}" cy="{cy}" r="1.6" fill="{c}"/>',
                f'<circle cx="{cx + 3.5}" cy="{cy}" r="1.6" fill="{c}"/>',
                f'<line x1="{cx}" y1="{cy - 9}" x2="{cx}" y2="{cy - 6}" stroke="{c}" stroke-width="1.6"/>']
    elif s.genre == "lumiere":
        d = 6.4
        out += [f'<circle cx="{cx}" cy="{cy}" r="9" fill="#fffbe6" stroke="{c}" stroke-width="1.6"/>',
                f'<line x1="{cx - d}" y1="{cy - d}" x2="{cx + d}" y2="{cy + d}" stroke="{c}" stroke-width="1.6"/>',
                f'<line x1="{cx - d}" y1="{cy + d}" x2="{cx + d}" y2="{cy - d}" stroke="{c}" stroke-width="1.6"/>']
    elif s.genre == "appareil":
        out += [f'<rect x="{x + 3}" y="{cy - 10}" width="{w - 6}" height="20" rx="4" fill="#fff" stroke="{c}" stroke-width="1.6"/>',
                f'<text x="{cx}" y="{cy + 4}" {POLICE} font-size="10" font-weight="bold" text-anchor="middle" fill="{c}">{escape(s.texte)}</text>']
    else:  # rj45, tv, poe
        lib = {"rj45": "RJ", "tv": "TV", "poe": "PoE"}[s.genre]
        out += [f'<rect x="{cx - 11}" y="{cy - 9}" width="22" height="18" rx="3" fill="#eef8f4" stroke="{c}" stroke-width="1.6"/>',
                f'<text x="{cx}" y="{cy + 3.5}" {POLICE} font-size="8.5" font-weight="bold" text-anchor="middle" fill="{c}">{lib}</text>']
    if s.genre in ("prise", "lumiere", "appareil"):
        out.append(f'<text x="{cx}" y="{y + 32}" {POLICE} font-size="8.5" text-anchor="middle" fill="#555">{escape(s.etiquette)}</text>')
    return out


def _disposer(symboles: list[Symbole], largeur_int: float) -> tuple[list[tuple[Symbole, float, float]], float]:
    """Place les symboles en lignes dans une largeur donnée ; retourne les positions et la hauteur utilisée."""
    pos, x, y = [], 0.0, 0.0
    for s in symboles:
        w = _largeur_symbole(s)
        if x and x + w > largeur_int:
            x, y = 0.0, y + 40
        pos.append((s, x, y))
        x += w + 2
    return pos, (y + 40 if symboles else 0)


@dataclass
class Disposition:
    largeur: float
    hauteur: float
    boites: list[tuple[Piece, float, float, float, float]]      # pièce, x, y, largeur, hauteur
    positions: dict[str, tuple[float, float]]                  # id du symbole → coin haut-gauche
    symboles: dict[str, Symbole]


def identifiants(pieces: list[Piece]) -> list[tuple[str, Piece, Symbole]]:
    """Identifiant stable de chaque symbole : pièce | genre | étiquette | rang."""
    vus: dict[str, int] = {}
    sortie = []
    for p in pieces:
        for s in p.symboles:
            base = f"{_cle(p.nom)}|{s.genre}|{s.etiquette}|{s.texte}"
            n = vus.get(base, 0)
            vus[base] = n + 1
            sortie.append((f"{base}|{n}", p, s))
    return sortie


def disposer(pieces: list[Piece], surfaces: dict[str, float] | None = None, fond: tuple[int, int] | None = None) -> Disposition:
    """Disposition automatique des pièces en rangées, et des symboles dans chaque pièce.
    ``fond`` : taille (largeur, hauteur) d'une image de plan : la zone de dessin prend ses proportions."""
    surfaces = {_cle(k): v for k, v in (surfaces or {}).items() if v}
    for p in pieces:
        p.surface = surfaces.get(_cle(p.nom), p.surface)
    marge, gap, y0 = 24, 18, 52
    ids = identifiants(pieces)
    par_piece: dict[int, list[str]] = {}
    for ident, p, s in ids:
        par_piece.setdefault(id(p), []).append(ident)
    symboles = {ident: s for ident, _, s in ids}

    boites, positions = [], {}
    x, y, h_ligne, largeur = marge, y0, 0.0, 600.0
    for p in pieces:
        if p.surface:
            larg = min(LARG_MAX - 2 * marge, max(150, 46 * math.sqrt(p.surface)))
        else:
            n = sum(_largeur_symbole(s) + 2 for s in p.symboles)
            larg = min(LARG_MAX - 2 * marge, max(150, min(n + 24, 360)))
        pos, h_sym = _disposer(p.symboles, larg - 20)
        haut = max(90, 34 + h_sym + 12, (larg * 0.62) if p.surface else 0)
        if x > marge and x + larg > LARG_MAX - marge:
            x, y, h_ligne = marge, y + h_ligne + gap, 0.0
        boites.append((p, x, y, larg, haut))
        for ident, (_s, sx, sy) in zip(par_piece.get(id(p), []), pos):
            positions[ident] = (x + 10 + sx, y + 30 + sy)
        x += larg + gap
        h_ligne = max(h_ligne, haut)
        largeur = max(largeur, x + marge - gap)
    hauteur = y + h_ligne + 80
    if fond:
        largeur = max(largeur, LARG_MAX)
        hauteur = max(hauteur, y0 + (largeur - 2 * marge) * fond[1] / max(fond[0], 1) + 80)
    return Disposition(largeur, hauteur, boites, positions, symboles)


def _legende(largeur: float, hauteur: float, marge: int = 24) -> list[str]:
    out = []
    yl = hauteur - 34
    legende = [Symbole("prise", ""), Symbole("lumiere", ""), Symbole("appareil", "", "Four"),
               Symbole("rj45", couleur=COUL_RESEAU), Symbole("tv", couleur=COUL_RESEAU), Symbole("poe", couleur=COUL_RESEAU)]
    textes = ["Prise de courant", "Point lumineux", "Circuit spécialisé", "Prise RJ45", "Prise TV", "Appareil PoE"]
    xl = marge
    for s, t in zip(legende, textes):
        s.etiquette = ""
        out += _dessiner_symbole(s, xl, yl - 12)
        w = _largeur_symbole(s)
        out.append(f'<text x="{xl + w + 4}" y="{yl + 4}" {POLICE} font-size="11" fill="#333">{t}</text>')
        xl += w + 16 + 7 * len(t)
    out.append(f'<text x="{largeur - marge:.0f}" y="{hauteur - 8:.0f}" {POLICE} font-size="10" text-anchor="end" fill="#999">'
               f'Cx = numéro du circuit · couleur = type du différentiel · plan de repérage, pas à l\'échelle</text>')
    return out


def generer_svg_plan(pieces: list[Piece], titre: str = "Plan des pièces", surfaces: dict[str, float] | None = None,
                     positions: dict | None = None, fond: dict | None = None, afficher_pieces: bool = True) -> str:
    """Plan en SVG. ``positions`` : positions déplacées à la main ({id: [x, y]}) ;
    ``fond`` : {"donnees": "data:image/…;base64,…", "largeur": l, "hauteur": h} (photo ou scan du plan)."""
    taille_fond = (fond["largeur"], fond["hauteur"]) if fond else None
    disp = disposer(pieces, surfaces, taille_fond)
    marge = 24
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{disp.largeur:.0f}" height="{disp.hauteur:.0f}" '
           f'viewBox="0 0 {disp.largeur:.0f} {disp.hauteur:.0f}">',
           '<rect width="100%" height="100%" fill="#fff"/>',
           f'<text x="{marge}" y="28" {POLICE} font-size="16" font-weight="bold" fill="#222">{escape(titre)}</text>']
    if fond:
        l_img = disp.largeur - 2 * marge
        h_img = l_img * fond["hauteur"] / max(fond["largeur"], 1)
        out.append(f'<image href="{fond["donnees"]}" x="{marge}" y="52" width="{l_img:.0f}" height="{h_img:.0f}" '
                   f'preserveAspectRatio="xMidYMid meet" opacity="0.85"/>')
    if not pieces:
        out.append(f'<text x="{marge}" y="80" {POLICE} font-size="13" fill="#888">Aucune pièce : renseigne la colonne « Pièce » des modules.</text>')
    if afficher_pieces:
        for p, x, y, larg, haut in disp.boites:
            out.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{larg:.0f}" height="{haut:.0f}" fill="{"none" if fond else "#fcfcfc"}" '
                       f'stroke="#444" stroke-width="2.5"/>')
            entete = p.nom + (f" – {p.surface:g} m²" if p.surface else "")
            out.append(f'<text x="{x + 10:.0f}" y="{y + 20:.0f}" {POLICE} font-size="12.5" font-weight="bold" fill="#222">{escape(entete)}</text>')
    positions = positions or {}
    for ident, s in disp.symboles.items():
        x, y = positions.get(ident) or disp.positions[ident]
        out += _dessiner_symbole(s, float(x), float(y))
    out += _legende(disp.largeur, disp.hauteur)
    out.append("</svg>")
    return "\n".join(out)


def donnees_composant(pieces: list[Piece], surfaces: dict[str, float] | None, positions: dict | None,
                      fond: dict | None, afficher_pieces: bool) -> dict:
    """Ce que le composant de plan interactif doit afficher (pièces, symboles, fond)."""
    taille_fond = (fond["largeur"], fond["hauteur"]) if fond else None
    disp = disposer(pieces, surfaces, taille_fond)
    positions = positions or {}
    symboles = []
    for ident, s in disp.symboles.items():
        x, y = positions.get(ident) or disp.positions[ident]
        symboles.append({"id": ident, "genre": s.genre, "etiquette": s.etiquette, "texte": s.texte, "couleur": s.couleur,
                         "largeur": _largeur_symbole(s), "x": float(x), "y": float(y)})
    marge = 24
    image = None
    if fond:
        l_img = disp.largeur - 2 * marge
        image = {"donnees": fond["donnees"], "x": marge, "y": 52, "largeur": l_img,
                 "hauteur": l_img * fond["hauteur"] / max(fond["largeur"], 1)}
    return {"largeur": disp.largeur, "hauteur": disp.hauteur, "image": image, "afficher_pieces": afficher_pieces,
            "pieces": [{"nom": p.nom + (f" – {p.surface:g} m²" if p.surface else ""), "x": x, "y": y, "largeur": l, "hauteur": h}
                       for p, x, y, l, h in disp.boites],
            "symboles": symboles}
