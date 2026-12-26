"""Étiquettes de rangée et dossier PDF d'Ostal Tableau."""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from datetime import date
from html import escape
from pathlib import Path

from .carnet import du_plus_recent, rappel_test, texte_terre
from .moteur import Resultat

PAS_MODULE_MM = 17.5        # largeur d'un module de tableau
HAUT_ETIQUETTE_MM = 15

POLICES_CANDIDATES = [
    (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
]

COULEURS_TYPE = {"AC": "#4a7bd0", "A": "#d08a2c", "F": "#8a4fc4", "B": "#c0392b"}


# ---------------------------------------------------------------- étiquettes

@dataclass
class Etiquette:
    modules: int
    titre: str
    lignes: list[str]
    couleur: str = "#333333"
    fond: str = "#ffffff"
    details: list[str] = field(default_factory=list)   # ce qui est branché dessus (vue de face interactive)
    role: str = ""                                      # parafoudre / diff / disj / contacteur (schéma de câblage)
    groupe: str = ""                                    # repère du différentiel dont il dépend
    depart: str = ""                                    # câble qui part de l'appareil (disjoncteur)


def _court(libelle: str, maxi: int = 18) -> str:
    texte = re.sub(r"\s*\(.*?\)", "", libelle)            # retire « (5 points lumineux) »
    texte = re.sub(r"\s*\[.*?\]", "", texte)
    texte = texte.replace(" – ", " ").strip()
    return texte if len(texte) <= maxi else texte[: maxi - 1] + "…"


def _couper(texte: str, largeur: int) -> list[str]:
    mots, lignes, cur = [], [], ""
    for m in (texte or "").split():
        while len(m) > largeur:                      # mot trop long : coupé avec un trait d'union
            mots.append(m[: largeur - 1] + "-")
            m = m[largeur - 1:]
        mots.append(m)
    for m in mots:
        if len(cur) + len(m) + (1 if cur else 0) <= largeur:
            cur = f"{cur} {m}".strip()
        else:
            if cur:
                lignes.append(cur)
            cur = m[:largeur]
    if cur:
        lignes.append(cur)
    return lignes


def etiquettes(res: Resultat, regles: dict) -> list[list[Etiquette]]:
    """Étiquettes rangée par rangée, dans l'ordre de montage."""
    mod = regles.get("modules", {})
    par_rangee = regles["modules_par_rangee"]
    elements: list[Etiquette] = []
    if res.parafoudre:
        n = mod.get("parafoudre", 2) * (2 if res.alimentation == "tri" else 1)
        elements.append(Etiquette(n, "Parafoudre", [], "#b58900", "#fff7e0",
                                  ["Protège toute l'installation des surtensions dues à la foudre.",
                                   "Raccordé en tête du tableau, avec son propre disjoncteur de protection et la terre."],
                                  role="parafoudre"))
    groupes: list[list[Etiquette]] = [[e] for e in elements]
    elements = []
    for d in res.differentiels:
        groupe: list[Etiquette] = []
        coul = COULEURS_TYPE.get(d.type, "#333")
        n = mod.get("id_4p", 4) if d.tetrapolaire else mod.get("id_2p", 2)
        lignes = [f"{d.calibre} A type {d.type}" + (" S" if d.selectif else "")]
        if d.sensibilite != 30:
            lignes.append(f"{d.sensibilite} mA")
        if d.phase:
            lignes.append("3 phases" if d.phase == "Tri" else f"Phase {d.phase}")
        groupe.append(Etiquette(n, d.repere, lignes, coul, "#f6f6f6",
                                [f"Interrupteur différentiel {d.calibre} A type {d.type}, {d.sensibilite} mA"
                                 + (" (sélectif)" if d.selectif else ""),
                                 f"Protège {len(d.circuits)} circuit(s), charge estimée {d.charge_estimee:g} A :"]
                                + [f"  n° {c.numero} – {c.libelle}" for c in d.circuits], role="diff", groupe=d.repere,
                                depart=f"{d.calibre} A"))
        for c in d.circuits:
            n = mod.get("disj_3p_n", 4) if c.triphase else mod.get("disj_1p_n", 1)
            largeur = 11 * n
            ap = regles["appareils"].get(c.appareil, {})
            nom = ap.get("court") or _court(c.libelle, 10 * n)
            pieces = [p for p, _ in c.par_piece() if p]
            lieu = pieces[0] + (f" +{len(pieces) - 1}" if len(pieces) > 1 else "") if pieces else ""
            lignes = _couper(nom, largeur)[:2] + _couper(lieu, largeur)[:1]
            det = [f"Circuit n° {c.numero} : {c.libelle}",
                   f"Disjoncteur {c.calibre} A" + (" 3P+N" if c.triphase else "") + f" · câble {c.section:g} mm²"
                   + f" · {c.longueur_m:g} m · chute de tension {c.chute_tension_pct:.1f} %",
                   f"Protégé par {d.repere} ({d.type})" + (f" · phase {c.phase}" if c.phase else "")]
            par = [(pc, q) for pc, q in c.par_piece() if pc]
            if par:
                det.append("Branché dans : " + ", ".join(f"{pc} ({q})" if q else pc for pc, q in par))
            if c.puissance_w:
                det.append(f"Puissance : {c.puissance_w:g} W")
            det += c.notes[:3]
            fils = "5G" if c.triphase else "3G"
            groupe.append(Etiquette(n, f"{c.numero} · {c.calibre}A", lignes[:3], coul, details=det, role="disj", groupe=d.repere,
                                    depart=f"{fils}{c.section:g} · {nom}".replace(".", ",")))
            if c.appareil == "chauffe_eau":
                groupe.append(Etiquette(mod.get("contacteur", 2), "Contact. HC", ["Chauffe-eau"], coul,
                                        details=[f"Contacteur heures creuses du chauffe-eau (circuit n° {c.numero})",
                                                 "Commandé par le signal heures creuses du compteur Linky."],
                                        role="contacteur", groupe=d.repere, depart=f"{fils}{c.section:g} · Chauffe-eau".replace(".", ",")))
        groupes.append(groupe)
    if regles.get("reserve_repartie", True) and res.rangees and len(groupes) > 1:
        r = _repartir(groupes, par_rangee, res.rangees)
        if r:
            return r
    # Un différentiel et ses circuits restent sur la même rangée quand c'est possible
    rangees: list[list[Etiquette]] = [[]]
    occupe = 0
    for groupe in groupes:
        taille = sum(e.modules for e in groupe)
        if occupe and occupe + taille > par_rangee and taille <= par_rangee:
            rangees.append([])
            occupe = 0
        for e in groupe:
            if occupe + e.modules > par_rangee and rangees[-1]:
                rangees.append([])
                occupe = 0
            rangees[-1].append(e)
            occupe += e.modules
    return rangees if rangees[0] else []


def _repartir(groupes: list[list[Etiquette]], par_rangee: int, nb_rangees: int) -> list[list[Etiquette]] | None:
    """Réserve répartie : les groupes (un différentiel et ses circuits), dans l'ordre, sur les rangées du coffret,
    aussi égales que possible (somme des carrés minimale) : des places libres sur chaque rangée."""
    tailles = [sum(e.modules for e in g) for g in groupes]
    if max(tailles) > par_rangee:
        return None
    n = len(groupes)
    k = min(nb_rangees, n)
    INF = float("inf")
    # meilleur[i][j] : somme des carrés des charges en plaçant les i premiers groupes sur j rangées
    meilleur = [[INF] * (k + 1) for _ in range(n + 1)]
    coupe = [[0] * (k + 1) for _ in range(n + 1)]
    meilleur[0][0] = 0
    for i in range(1, n + 1):
        for j in range(1, k + 1):
            somme = 0
            for d in range(i, 0, -1):                       # groupes d..i sur la rangée j
                somme += tailles[d - 1]
                if somme > par_rangee:
                    break
                v = meilleur[d - 1][j - 1] + somme * somme
                if v < meilleur[i][j]:
                    meilleur[i][j], coupe[i][j] = v, d - 1
    j = k                                                   # toutes les rangées servent
    if meilleur[n][j] == INF:
        return None
    morceaux, i = [], n
    while j > 0:
        d = coupe[i][j]
        morceaux.append([e for g in groupes[d:i] for e in g])
        i, j = d, j - 1
    return morceaux[::-1]


def svg_etiquettes(rangees: list[list[Etiquette]], regles: dict, echelle: float = 3.0) -> str:
    """Aperçu SVG des étiquettes (1 mm = ``echelle`` px)."""
    par_rangee = regles["modules_par_rangee"]
    w_mod = PAS_MODULE_MM * echelle
    h = HAUT_ETIQUETTE_MM * echelle
    marge, gap = 20, 34
    largeur = marge * 2 + par_rangee * w_mod
    hauteur = marge + len(rangees) * (h + gap) + 10
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{largeur:.0f}" height="{hauteur:.0f}" viewBox="0 0 {largeur:.0f} {hauteur:.0f}">',
         '<rect width="100%" height="100%" fill="#fff"/>']
    police = 'font-family="Segoe UI, Arial, sans-serif"'
    for r, rangee in enumerate(rangees):
        y = marge + r * (h + gap) + 16
        p.append(f'<text x="{marge}" y="{y - 6}" {police} font-size="12" font-weight="bold" fill="#444">Rangée {r + 1}</text>')
        p.append(f'<rect x="{marge}" y="{y}" width="{par_rangee * w_mod:.1f}" height="{h:.1f}" fill="#fafafa" stroke="#bbb" stroke-dasharray="3 2"/>')
        x = marge
        for e in rangee:
            w = e.modules * w_mod
            p.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h:.1f}" fill="{e.fond}" stroke="{e.couleur}" stroke-width="1.5"/>')
            p.append(f'<text x="{x + w / 2:.1f}" y="{y + 13}" {police} font-size="10" font-weight="bold" text-anchor="middle" fill="{e.couleur}">{escape(e.titre)}</text>')
            for k, l in enumerate(e.lignes[:3]):
                p.append(f'<text x="{x + w / 2:.1f}" y="{y + 24 + k * 9}" {police} font-size="7.5" text-anchor="middle" fill="#333">{escape(l)}</text>')
            x += w
    p.append("</svg>")
    return "\n".join(p)


# ---------------------------------------------------------------- PDF

def _trouver_polices() -> tuple[str, str] | None:
    for normale, grasse in POLICES_CANDIDATES:
        if Path(normale).exists() and Path(grasse).exists():
            return normale, grasse
    return None


def _nouveau_pdf():
    from fpdf import FPDF
    polices = _trouver_polices()
    if polices is None:
        raise RuntimeError("Aucune police TrueType trouvée (Segoe UI, Arial ou DejaVu) pour créer le PDF.")
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(True, margin=12)
    pdf.add_font("Ostal", "", polices[0])
    pdf.add_font("Ostal", "B", polices[1])
    pdf.set_font("Ostal", size=10)
    return pdf


def _svg_vers_pdf(pdf, svg: str, titre: str):
    """Ajoute une page avec un schéma SVG mis à l'échelle de la page."""
    svg = re.sub(r'font-family="[^"]*"', 'font-family="Ostal"', svg)
    svg = re.sub(r"<title>.*?</title>", "", svg, flags=re.S)        # bulles d'aide de la vue interactive
    m = re.search(r'width="([\d.]+)" height="([\d.]+)"', svg)
    w_px, h_px = (float(m.group(1)), float(m.group(2))) if m else (1000, 700)
    pdf.add_page()
    larg_dispo, haut_dispo = pdf.w - 20, pdf.h - 32
    ratio = min(larg_dispo / w_px, haut_dispo / h_px)
    pdf.image(io.BytesIO(svg.encode("utf-8")), x=10, y=22, w=w_px * ratio, h=h_px * ratio)
    pdf.set_xy(pdf.l_margin, 10)                 # titre après le dessin : un morceau de dessin masqué ne le recouvre pas
    pdf.set_font("Ostal", "B", 14)
    pdf.cell(0, 8, titre, new_x="LMARGIN", new_y="NEXT")


def _svg_en_pages(pdf, svg: str, titre: str):
    """Grand dessin (vue de face, câblage, coffret) sur une ou plusieurs pages, coupé entre deux rangées.
    Le SVG donne ses lignes de coupe possibles dans ``data-coupes`` ; sans elles, il tient sur une page."""
    m = re.search(r'width="([\d.]+)" height="([\d.]+)"', svg)
    if not m:
        return _svg_vers_pdf(pdf, svg, titre)
    w_px, h_px = float(m.group(1)), float(m.group(2))
    c = re.search(r'data-coupes="([^"]*)"', svg)
    coupes = sorted(float(v) for v in c.group(1).split(",") if v) if c else []
    larg_dispo, haut_dispo = pdf.w - 20, pdf.h - 32
    h_page = w_px * haut_dispo / larg_dispo                   # hauteur de dessin qui remplit la largeur de la page
    tranches, debut = [], 0.0
    limite = h_page * 2.2                                     # jusqu'à deux rangées par page, réduites pour tenir en hauteur
    while h_px - debut > limite + 0.5 and coupes:
        possibles = [y for y in coupes if debut + 40 < y <= debut + limite] or [y for y in coupes if y > debut + 40][:1]
        if not possibles or possibles[-1] >= h_px - 1:
            break
        tranches.append((debut, possibles[-1])); debut = possibles[-1]
    tranches.append((debut, h_px))
    corps = re.sub(r"^<svg[^>]*>", "", svg.strip(), count=1)
    for k, (a, b) in enumerate(tranches):
        # le PDF ne coupe pas au cadre : deux bandes blanches masquent ce qui dépasse au-dessus et au-dessous
        masques = (f'<rect x="-50" y="{a - 6000:.0f}" width="{w_px + 100:.0f}" height="6000" fill="#ffffff"/>'
                   f'<rect x="-50" y="{b:.0f}" width="{w_px + 100:.0f}" height="6000" fill="#ffffff"/>')
        morceau = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_px:.0f}" height="{b - a:.0f}" '
                   f'viewBox="0 {a:.0f} {w_px:.0f} {b - a:.0f}">' + corps.replace("</svg>", masques + "</svg>"))
        _svg_vers_pdf(pdf, morceau, titre + (f" ({k + 1}/{len(tranches)})" if len(tranches) > 1 else ""))


def _tableau(pdf, entetes: list[str], lignes: list[list[str]], largeurs: tuple | None = None):
    from fpdf.fonts import FontFace
    pdf.set_font("Ostal", size=8.5)
    style = FontFace(emphasis="BOLD", fill_color=(232, 238, 246))
    with pdf.table(col_widths=largeurs, text_align="LEFT", line_height=5, headings_style=style) as table:
        row = table.row()
        for e in entetes:
            row.cell(e)
        for l in lignes:
            row = table.row()
            for v in l:
                row.cell(str(v))


def _page_etiquettes(pdf, rangees: list[list[Etiquette]], regles: dict, suffixe: str = ""):
    pdf.add_page()
    pdf.set_font("Ostal", "B", 14)
    pdf.cell(0, 8, f"Étiquettes du tableau{suffixe} (taille réelle)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Ostal", size=9)
    pdf.cell(0, 5, f"Module de {PAS_MODULE_MM} mm. Imprimer à 100 % (sans « ajuster à la page »), découper le long des pointillés.",
             new_x="LMARGIN", new_y="NEXT")
    par_rangee = regles["modules_par_rangee"]
    y = pdf.get_y() + 6
    for r, rangee in enumerate(rangees):
        if y + HAUT_ETIQUETTE_MM + 12 > pdf.h - 12:
            pdf.add_page()
            y = 20
        pdf.set_font("Ostal", "B", 9)
        pdf.set_xy(10, y)
        pdf.cell(0, 5, f"Rangée {r + 1}")
        y += 6
        pdf.set_draw_color(150, 150, 150)
        pdf.set_dash_pattern(dash=1, gap=1)
        pdf.rect(10, y, par_rangee * PAS_MODULE_MM, HAUT_ETIQUETTE_MM)
        pdf.set_dash_pattern()
        x = 10
        for e in rangee:
            w = e.modules * PAS_MODULE_MM
            rgb = tuple(int(e.couleur.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
            fond = tuple(int(e.fond.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
            pdf.set_draw_color(*rgb)
            pdf.set_fill_color(*fond)
            pdf.rect(x, y, w, HAUT_ETIQUETTE_MM, style="DF")
            pdf.set_text_color(*rgb)
            pdf.set_font("Ostal", "B", 7)
            pdf.set_xy(x, y + 1)
            pdf.cell(w, 3.5, e.titre, align="C")
            pdf.set_text_color(40, 40, 40)
            pdf.set_font("Ostal", size=5.5)
            for k, l in enumerate(e.lignes[:3]):
                pdf.set_xy(x, y + 5 + k * 3)
                pdf.cell(w, 3, l, align="C")
            x += w
        pdf.set_text_color(0, 0, 0)
        pdf.set_draw_color(0, 0, 0)
        y += HAUT_ETIQUETTE_MM + 8


def _titre(pdf, texte: str, taille: int = 14):
    pdf.set_font("Ostal", "B", taille)
    pdf.cell(0, 8, texte, new_x="LMARGIN", new_y="NEXT")


def _puces(pdf, items, taille: float = 9):
    pdf.set_font("Ostal", size=taille)
    for a in items:
        pdf.multi_cell(0, 5, f"• {a}", new_x="LMARGIN", new_y="NEXT")


def _pages_tableau(pdf, res: Resultat, regles: dict, svg: str, suffixe: str):
    _svg_vers_pdf(pdf, svg, f"Schéma unifilaire{suffixe}")
    pdf.add_page()
    _titre(pdf, f"Circuits{suffixe}")
    lignes = []
    for d in res.differentiels:
        for c in d.circuits:
            lignes.append([c.numero, f"{d.repere} {d.type} {d.calibre}A" + (f" {d.sensibilite}mA" if d.sensibilite != 30 else ""),
                           c.phase or "–", c.libelle, f"{c.calibre} A" + (" 3P+N" if c.triphase else ""),
                           f"{c.section:g} mm²", f"{c.longueur_m:g} m", f"{c.chute_tension_pct:.1f} %"])
    lignes.sort(key=lambda l: l[0])
    if lignes:
        _tableau(pdf, ["N°", "Différentiel", "Phase", "Circuit", "Disjoncteur", "Section", "Long.", "ΔU"], lignes,
                 (10, 36, 14, 106, 26, 20, 18, 17))
    pdf.ln(4)
    _titre(pdf, f"Matériel{suffixe}", 12)
    if res.materiel:
        _tableau(pdf, ["Désignation", "Calibre / réf.", "Quantité", "Modules"],
                 [[m["Désignation"], m["Calibre / réf."], m["Quantité"], m["Modules (18 mm)"] or ""] for m in res.materiel],
                 (150, 50, 35, 25))
    if res.alertes:
        pdf.ln(4)
        _titre(pdf, "Points à vérifier", 12)
        _puces(pdf, res.alertes)
    rangees = etiquettes(res, regles)
    if rangees:
        from .vue_face import svg_cablage, svg_tableau
        _svg_en_pages(pdf, svg_tableau(rangees, res, regles, f"Vue de face du tableau{suffixe}"), f"Vue de face du tableau{suffixe}")
        _svg_en_pages(pdf, svg_cablage(rangees, res, regles, f"Câblage du tableau{suffixe}"), f"Câblage du tableau{suffixe}")
    if rangees:
        _page_etiquettes(pdf, rangees, regles, suffixe)


def dossier_pdf(nom: str, installation, regles: dict, svg_schema, reseau=None, svg_reseau: str | None = None,
                svg_plan: str | None = None, controle=None, chiffrage=None, diagnostic=None, consuel=None, carnet=None) -> bytes:
    """Dossier complet : résumé, tableaux (schéma, circuits, matériel, étiquettes), contrôle des pièces,
    réseau, plan, chiffrage et diagnostic de l'existant.

    ``installation`` : {nom du tableau: Resultat} (ou un seul Resultat) ; ``svg_schema`` : {nom: svg} (ou un svg).
    ``chiffrage`` : (lignes, totaux) ; ``controle`` : ResultatControle ; ``diagnostic`` : ResultatDiagnostic."""
    if isinstance(installation, Resultat):
        installation, svg_schema = {"Principal": installation}, {"Principal": svg_schema}
    principal = installation["Principal"]
    pdf = _nouveau_pdf()
    pdf.set_title(f"{nom} – Bordéo Tableau")
    pdf.set_creator("Bordéo Tableau")

    # Page de garde
    pdf.add_page()
    pdf.set_font("Ostal", "B", 22)
    pdf.cell(0, 14, nom, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Ostal", size=11)
    pdf.cell(0, 7, f"Dossier de l'installation électrique – {date.today():%d/%m/%Y}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    alim = "triphasé" if principal.alimentation == "tri" else "monophasé"
    resume = [["Alimentation", f"{alim}, abonnement {principal.abonnement_kva} kVA"],
              ["Parafoudre", "oui" if principal.parafoudre else "non"]]
    for n, r in installation.items():
        lib = "Tableau de la maison (principal)" if n == "Principal" else f"Tableau divisionnaire « {n} »"
        resume.append([lib, f"{len(r.circuits)} circuits – {len(r.differentiels)} différentiels – "
                            f"{r.modules} modules – {r.rangees} rangée(s)"])
    if principal.charges_phases:
        ch = principal.charges_phases
        resume.append(["Charges estimées par phase", f"L1 {ch['L1']} A · L2 {ch['L2']} A · L3 {ch['L3']} A"])
    if reseau is not None:
        resume.append(["Réseau multimédia", f"{reseau.options.grade} – {reseau.ports_total} connecteurs RJ45 – switch {reseau.taille_switch} ports"])
    if controle is not None:
        resume.append(["Contrôle des pièces", "conforme" if not controle.nb_problemes else f"{controle.nb_problemes} point(s) à revoir"])
    if chiffrage is not None:
        from .chiffrage import euros
        resume.append(["Chiffrage du matériel (indicatif)", euros(chiffrage[1]["Total"])])
    if diagnostic is not None and diagnostic.constats:
        nb = {n: len(diagnostic.par_niveau(n)) for n in ("Danger", "Non conforme", "Conseillé")}
        resume.append(["Diagnostic de l'existant", f"{nb['Danger']} danger(s), {nb['Non conforme']} non-conformité(s), {nb['Conseillé']} conseil(s)"])
    _tableau(pdf, ["Élément", "Valeur"], resume, (70, 190))
    pdf.ln(6)
    pdf.set_font("Ostal", size=9)
    pdf.multi_cell(0, 5, "Document de préparation établi avec Bordéo Tableau. Il ne remplace ni le texte de la norme "
                         "NF C 15-100, ni les notices des fabricants, ni le contrôle du Consuel, ni un diagnostic officiel.")

    # Tableaux
    for n, r in installation.items():
        suffixe = "" if n == "Principal" and len(installation) == 1 else (" – maison" if n == "Principal" else f" – {n}")
        _pages_tableau(pdf, r, regles, svg_schema[n], suffixe)

    # Contrôle pièce par pièce
    if controle is not None and (controle.lignes or controle.logement):
        pdf.add_page()
        _titre(pdf, "Contrôle pièce par pièce")
        if controle.lignes:
            _tableau(pdf, ["Pièce", "Type", "Surface", "Prises", "Points lum.", "État", "Remarques"],
                     [[l.piece, l.type, f"{l.surface:g} m²" if l.surface else "–", f"{l.prises} / {l.prises_min}",
                       f"{l.points} / {l.points_min}", "OK" if l.ok else "À revoir", " ; ".join(l.remarques)]
                      for l in controle.lignes], (35, 30, 18, 18, 22, 18, 119))
        if controle.logement:
            pdf.ln(4)
            _titre(pdf, "À l'échelle du logement", 12)
            _puces(pdf, controle.logement)
        if controle.non_declarees:
            pdf.ln(2)
            _puces(pdf, [f"Pièces des circuits non déclarées dans la liste des pièces : {', '.join(controle.non_declarees)}"])

    # Réseau multimédia
    if reseau is not None and svg_reseau:
        _svg_vers_pdf(pdf, svg_reseau, "Réseau multimédia")
        from .vue_face import svg_coffret
        _svg_en_pages(pdf, svg_coffret(reseau, "Coffret de communication"), "Coffret de communication")
        from .vue_face import svg_brassage, svg_rj45
        _svg_en_pages(pdf, svg_brassage(reseau, "Brassage du coffret"), "Brassage du coffret")
        _svg_vers_pdf(pdf, svg_rj45(reseau.options.code_rj45), "Câbler une prise RJ45")
        pdf.add_page()
        _titre(pdf, "Coffret de communication et matériel réseau")
        _puces(pdf, reseau.coffret, 9.5)
        pdf.ln(3)
        _tableau(pdf, ["Désignation", "Quantité", "Remarque"],
                 [[m["Désignation"], m["Quantité"], m["Remarque"]] for m in reseau.materiel], (150, 35, 75))
        if reseau.alertes:
            pdf.ln(4)
            _titre(pdf, "Points à vérifier (réseau)", 12)
            _puces(pdf, reseau.alertes)

    # Plan des pièces
    if svg_plan:
        _svg_vers_pdf(pdf, svg_plan, "Plan des pièces")

    # Chiffrage
    if chiffrage is not None and chiffrage[0]:
        from .chiffrage import euros
        lignes, tot = chiffrage
        pdf.add_page()
        _titre(pdf, "Chiffrage du matériel (prix indicatifs TTC)")
        _tableau(pdf, ["Catégorie", "Article", "Quantité", "Prix unitaire", "Total"],
                 [[l.categorie, l.designation, f"{l.quantite:g} {l.unite}".strip(),
                   euros(l.prix_unitaire) if l.connu else "à saisir", euros(l.total)] for l in lignes],
                 (28, 150, 28, 30, 30))
        pdf.ln(3)
        _tableau(pdf, ["Catégorie", "Montant"], [[k, euros(v)] for k, v in tot.items()], (60, 40))

    # Diagnostic de l'existant
    if diagnostic is not None and diagnostic.constats:
        pdf.add_page()
        _titre(pdf, "Diagnostic de l'installation existante")
        _tableau(pdf, ["Niveau", "Sujet", "Constat", "Action"],
                 [[k.niveau, k.sujet, k.constat, k.action] for k in diagnostic.constats], (24, 40, 95, 108))
        pdf.ln(3)
        pdf.set_font("Ostal", size=8.5)
        pdf.multi_cell(0, 4.5, "Auto-diagnostic indicatif, établi à partir de ce qui a été saisi. Seul un diagnostiqueur "
                               "certifié peut établir l'état officiel de l'installation intérieure d'électricité.")

    # Préparation du Consuel
    if consuel is not None and consuel[0]:
        points, coches = consuel
        pdf.add_page()
        _titre(pdf, "Préparation de la visite du Consuel")
        _tableau(pdf, ["Rubrique", "Point", "État", "Détail"],
                 [[p.categorie, p.texte,
                   ("OK" if p.auto else "À corriger") if p.auto is not None else ("Vérifié" if coches.get(p.id) else "À vérifier"),
                   p.detail] for p in points], (32, 120, 24, 91))
        pdf.ln(3)
        pdf.set_font("Ostal", size=8.5)
        pdf.multi_cell(0, 4.5, "Liste indicative des points habituellement contrôlés ; elle ne garantit pas l'obtention de "
                               "l'attestation de conformité.")

    # Carnet d'entretien (seulement s'il contient des interventions)
    if carnet is not None and carnet.interventions:
        pdf.add_page()
        _titre(pdf, "Carnet d'entretien")
        rappel = rappel_test(carnet)
        pdf.set_font("Ostal", size=9)
        pdf.multi_cell(0, 5, new_x="LMARGIN", new_y="NEXT", text=f"Test des différentiels – {rappel.statut} : "
                             + (f"dernier test le {rappel.dernier:%d/%m/%Y}, prochain conseillé le {rappel.prochain:%d/%m/%Y} "
                                f"(tous les {carnet.frequence_mois} mois, repère indicatif)." if rappel.dernier else rappel.message))
        pdf.multi_cell(0, 5, texte_terre(carnet), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        _tableau(pdf, ["Date", "Type", "Circuit / appareil", "Valeur", "Fait par", "Note"],
                 [[f"{i.date:%d/%m/%Y}", i.type, i.circuit, f"{i.valeur:g} {i.unite}".strip() if i.valeur is not None else "",
                   i.par, i.note] for i in du_plus_recent(carnet)], (24, 60, 50, 24, 32, 87))

    return bytes(pdf.output())


def etiquettes_pdf(nom: str, res: Resultat, regles: dict) -> bytes:
    pdf = _nouveau_pdf()
    pdf.set_title(f"{nom} – étiquettes")
    _page_etiquettes(pdf, etiquettes(res, regles), regles)
    return bytes(pdf.output())
