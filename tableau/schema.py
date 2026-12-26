"""Génération du schéma unifilaire en SVG (aucune dépendance externe)."""
from __future__ import annotations

from html import escape

from .moteur import Resultat

COULEURS_TYPE = {"AC": "#4a7bd0", "A": "#d08a2c", "F": "#8a4fc4", "B": "#c0392b"}

LARG_COL = 270
H_CIRCUIT = 58
MARGE = 30
Y_TETE = 30
Y_BUS = 150
Y_ID = 175
H_ID = 56


POLICE = "Segoe UI, Arial, sans-serif"


def _txt(x, y, s, taille=12, poids="normal", ancre="start", couleur="#222"):
    return (f'<text x="{x}" y="{y}" font-family="{POLICE}" font-size="{taille}" '
            f'font-weight="{poids}" text-anchor="{ancre}" fill="{couleur}">{escape(str(s))}</text>')


def generer_svg(res: Resultat, titre: str = "Tableau électrique") -> str:
    ids = res.differentiels
    n_cols = max(1, len(ids))
    max_circ = max((len(d.circuits) for d in ids), default=0)
    largeur = max(MARGE * 2 + n_cols * LARG_COL, 720)
    hauteur = Y_ID + H_ID + 30 + max_circ * H_CIRCUIT + 60

    p: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{largeur}" height="{hauteur}" '
        f'viewBox="0 0 {largeur} {hauteur}">',
        f'<rect width="{largeur}" height="{hauteur}" fill="#ffffff"/>',
        _txt(MARGE, 22, titre, 16, "bold"),
    ]

    # Disjoncteur de branchement
    xc = largeur / 2
    p.append(f'<rect x="{xc - 130}" y="{Y_TETE + 10}" width="260" height="50" rx="6" fill="#f2f2f2" stroke="#333"/>')
    tri = res.alimentation == "tri"
    if res.nom_tableau != "Principal":
        p.append(_txt(xc, Y_TETE + 31, f"Tableau divisionnaire « {res.nom_tableau} »", 12, "bold", "middle"))
        p.append(_txt(xc, Y_TETE + 49, "Interrupteur-sectionneur de tête", 11, ancre="middle", couleur="#555"))
    else:
        p.append(_txt(xc, Y_TETE + 31, "Disjoncteur de branchement " + ("tétrapolaire " if tri else "") + "500 mA", 12, "bold", "middle"))
    cal = (f"≈ {res.calibre_branchement} A par phase" if tri else f"{res.calibre_branchement} A") if res.calibre_branchement else "selon contrat"
    if res.nom_tableau == "Principal":
        p.append(_txt(xc, Y_TETE + 49, f"Abonnement {res.abonnement_kva} kVA {'tri' if tri else 'mono'} – réglage {cal}", 11, ancre="middle", couleur="#555"))
    if tri and res.charges_phases:
        ch = res.charges_phases
        p.append(_txt(largeur - MARGE, 22, f"Charges estimées : L1 {ch['L1']} A · L2 {ch['L2']} A · L3 {ch['L3']} A",
                      11, ancre="end", couleur="#555"))
    p.append(f'<line x1="{xc}" y1="{Y_TETE + 60}" x2="{xc}" y2="{Y_BUS}" stroke="#333" stroke-width="2"/>')

    if res.parafoudre:
        p.append(f'<rect x="{xc + 150}" y="{Y_BUS - 50}" width="120" height="34" rx="5" fill="#fff7e0" stroke="#b58900"/>')
        p.append(_txt(xc + 210, Y_BUS - 29, "Parafoudre", 11, "bold", "middle"))
        p.append(f'<line x1="{xc}" y1="{Y_BUS - 33}" x2="{xc + 150}" y2="{Y_BUS - 33}" stroke="#b58900" stroke-dasharray="4 3"/>')

    if not ids:
        p.append(_txt(xc, Y_BUS + 40, "Aucun circuit : ajoute des appareils.", 13, ancre="middle", couleur="#888"))
        p.append("</svg>")
        return "\n".join(p)

    # Bus horizontal
    x0 = MARGE + LARG_COL / 2
    x1 = MARGE + (n_cols - 1) * LARG_COL + LARG_COL / 2
    p.append(f'<line x1="{min(x0, xc)}" y1="{Y_BUS}" x2="{max(x1, xc)}" y2="{Y_BUS}" stroke="#333" stroke-width="2"/>')

    for k, d in enumerate(ids):
        cx = MARGE + k * LARG_COL + LARG_COL / 2
        coul = COULEURS_TYPE.get(d.type, "#555")
        p.append(f'<line x1="{cx}" y1="{Y_BUS}" x2="{cx}" y2="{Y_ID}" stroke="#333" stroke-width="2"/>')
        p.append(f'<rect x="{cx - 110}" y="{Y_ID}" width="220" height="{H_ID}" rx="6" fill="{coul}" fill-opacity="0.12" stroke="{coul}" stroke-width="2"/>')
        poles = "4P" if d.tetrapolaire else "2P"
        titre_id = f"{d.repere} – Inter. diff. {poles} {d.calibre} A" if tri else f"{d.repere} – Inter. diff. {d.calibre} A"
        p.append(_txt(cx, Y_ID + 22, titre_id, 13, "bold", "middle", coul))
        sous = f"{d.sensibilite} mA type {d.type}" + (" S" if d.selectif else "") + (" – dédié" if d.dedie else "")
        sous += (f" – {'3 phases' if d.tetrapolaire else 'phase ' + d.phase}" if tri and d.phase else f" – {len(d.circuits)} circuit(s)")
        p.append(_txt(cx, Y_ID + 42, sous, 11, ancre="middle", couleur="#333"))

        # Bus vertical des circuits
        xb = cx - 100
        y_debut = Y_ID + H_ID
        y_fin = y_debut + 30 + (len(d.circuits) - 1) * H_CIRCUIT + 22
        p.append(f'<line x1="{xb}" y1="{y_debut}" x2="{xb}" y2="{y_fin}" stroke="{coul}" stroke-width="2"/>')

        for j, c in enumerate(d.circuits):
            y = y_debut + 30 + j * H_CIRCUIT
            p.append(f'<line x1="{xb}" y1="{y + 22}" x2="{xb + 18}" y2="{y + 22}" stroke="{coul}" stroke-width="2"/>')
            p.append(f'<rect x="{xb + 18}" y="{y}" width="40" height="44" rx="4" fill="#fff" stroke="#333"/>')
            p.append(_txt(xb + 38, y + 20, f"{c.calibre}A", 12, "bold", "middle"))
            p.append(_txt(xb + 38, y + 36, "C", 10, ancre="middle", couleur="#777"))
            libelle = c.libelle if len(c.libelle) <= 26 else c.libelle[:25] + "…"
            p.append(_txt(xb + 66, y + 18, f"{c.numero}. {libelle}", 12, "bold"))
            detail = ("3P+N – " if c.triphase else "") + f"{c.section:g} mm² – {c.longueur_m:g} m – ΔU {c.chute_tension_pct:.1f} %"
            p.append(_txt(xb + 66, y + 35, detail, 11, couleur="#555"))

    # Légende
    yl = hauteur - 22
    xl = MARGE
    for t, coul in COULEURS_TYPE.items():
        p.append(f'<rect x="{xl}" y="{yl - 11}" width="14" height="14" fill="{coul}" fill-opacity="0.3" stroke="{coul}"/>')
        p.append(_txt(xl + 20, yl, f"Type {t}", 11))
        xl += 85
    p.append(_txt(largeur - MARGE, yl, "Prototype Bordéo Tableau – à faire valider", 10, ancre="end", couleur="#999"))
    p.append("</svg>")
    return "\n".join(p)
