"""Vues de face dessinées (SVG) : le tableau électrique tel qu'il sera monté, rangée par rangée, et le coffret de
communication (arrivée opérateur, bandeau de brassage, switch, box, répartiteur TV).

Dessins indicatifs : l'ordre et le nombre de modules suivent les étiquettes (module de 17,5 mm), les couleurs suivent le
type des différentiels. Le modèle exact des appareils dépend de la marque choisie."""
from __future__ import annotations

from html import escape

from .export import COULEURS_TYPE, Etiquette
from .moteur import Resultat
from .reseau import ResultatReseau

MM = 2.0                    # px par millimètre
MODULE = 17.5 * MM          # largeur d'un module
HAUT_APP = 88 * MM          # hauteur d'un appareil modulaire
HAUT_ETIQ = 15 * MM         # bande d'étiquettes au-dessus de chaque rangée
PAS_RANGEE = HAUT_ETIQ + HAUT_APP + 34
POLICE = 'font-family="Segoe UI, Arial, sans-serif"'


def _t(x, y, texte, taille=10, poids="normal", ancre="middle", couleur="#222"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" {POLICE} font-size="{taille}" font-weight="{poids}" '
            f'text-anchor="{ancre}" fill="{couleur}">{escape(str(texte))}</text>')


def _rect(x, y, w, h, fond, trait="#9a9a9a", rx=3, epaisseur=1, extra=""):
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fond}" '
            f'stroke="{trait}" stroke-width="{epaisseur}" {extra}/>')


# ---------------------------------------------------------------- tableau électrique

def _genre(e: Etiquette) -> str:
    if e.titre == "Parafoudre":
        return "parafoudre"
    if e.titre.startswith("Contact"):
        return "contacteur"
    if e.fond == "#f6f6f6":
        return "differentiel"
    return "disjoncteur"


def _appareil(e: Etiquette, x: float, y: float) -> list[str]:
    """Un appareil modulaire vu de face, sa bande d'étiquette au-dessus."""
    w, g = e.modules * MODULE, _genre(e)
    detail = escape(" | ".join(e.details), quote=True)
    p = [f'<g class="appareil" data-detail="{detail}"><title>{escape(chr(10).join(e.details))}</title>']
    # étiquette (sur le capot, au-dessus de l'appareil)
    p.append(_rect(x + 1, y, w - 2, HAUT_ETIQ - 3, "#ffffff", e.couleur, 2, 1))
    p.append(_t(x + w / 2, y + 10, e.titre, 7.5, "bold", couleur=e.couleur))
    for k, ligne in enumerate(e.lignes[:2]):
        p.append(_t(x + w / 2, y + 18 + k * 7, ligne, 6.2, couleur="#333"))
    # corps
    ya = y + HAUT_ETIQ
    fond = {"parafoudre": "#fff3c4", "contacteur": "#f2f2f2"}.get(g, "#fbfbfa")
    p.append(_rect(x + 1, ya, w - 2, HAUT_APP, fond, "#8c8c8c", 4, 1.2))
    p.append(_rect(x + 1, ya + HAUT_APP * 0.34, w - 2, HAUT_APP * 0.32, "#efefec", "#c4c4c0", 0, 0.8))   # face avant
    # manette
    lm = min(w - 12, 22 if g != "differentiel" else 30)
    p.append(_rect(x + (w - lm) / 2, ya + HAUT_APP * 0.38, lm, HAUT_APP * 0.13,
                   e.couleur if g in ("disjoncteur", "differentiel") else "#555", "#333", 2, 0.8))
    if g == "differentiel":
        p.append(f'<circle cx="{x + w - 12:.1f}" cy="{ya + HAUT_APP * 0.6:.1f}" r="5" fill="#f4d03f" stroke="#7a6a1a"/>')
        p.append(_t(x + w - 12, ya + HAUT_APP * 0.6 + 3, "T", 7, "bold"))
        p.append(_t(x + w / 2, ya + HAUT_APP * 0.8, e.lignes[0] if e.lignes else "", 7.5, "bold"))
        p.append(_t(x + w / 2, ya + HAUT_APP * 0.9, "30 mA" if not any("mA" in l for l in e.lignes) else "", 7))
    elif g == "parafoudre":
        p.append(_t(x + w / 2, ya + HAUT_APP * 0.8, "⚡ Parafoudre", 7.5, "bold", couleur="#8a6d00"))
    elif g == "contacteur":
        p.append(_t(x + w / 2, ya + HAUT_APP * 0.8, "HC / HP", 7.5, "bold"))
    else:
        calibre = e.titre.split("·")[-1].strip() if "·" in e.titre else ""
        p.append(_t(x + w / 2, ya + HAUT_APP * 0.8, calibre, 8.5, "bold"))
    # bornes à vis en haut et en bas
    for yy in (ya + 8, ya + HAUT_APP - 8):
        for k in range(e.modules):
            p.append(f'<circle cx="{x + MODULE * (k + 0.5):.1f}" cy="{yy:.1f}" r="3" fill="#ddd" stroke="#888" stroke-width="0.7"/>')
    p.append("</g>")
    return p


def svg_tableau(rangees: list[list[Etiquette]], res: Resultat, regles: dict, titre: str = "Tableau électrique") -> str:
    par = regles["modules_par_rangee"]
    marge, haut_entete = 34, 120
    largeur_int = par * MODULE
    largeur = largeur_int + 2 * marge
    n = max(1, len(rangees), res.rangees or 0)                 # rangées vides de réserve comprises
    rangees = rangees + [[] for _ in range(n - len(rangees))]
    h_coffret = n * PAS_RANGEE + 70
    hauteur = haut_entete + h_coffret + 50
    coupes = ",".join(f"{haut_entete + 20 + r * PAS_RANGEE - 4:.0f}" for r in range(1, n + 1))
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{largeur:.0f}" height="{hauteur:.0f}" viewBox="0 0 {largeur:.0f} {hauteur:.0f}" data-coupes="{coupes}">',
         _rect(0, 0, largeur, hauteur, "#ffffff", "none", 0)]
    p.append(_t(largeur / 2, 22, titre, 15, "bold"))
    # disjoncteur de branchement (fourni par le gestionnaire de réseau, au-dessus du tableau dans la gaine technique)
    xb = largeur / 2 - 70
    p.append(_rect(xb, 36, 140, 64, "#f3f6fa", "#5b7aa6", 6, 1.5))
    p.append(_t(largeur / 2, 54, "Disjoncteur de branchement", 9, "bold", couleur="#2c4a73"))
    p.append(_t(largeur / 2, 68, f"{res.abonnement_kva} kVA · 500 mA", 8.5, couleur="#2c4a73"))
    p.append(_t(largeur / 2, 82, "(fourni par Enedis, réglé à " + (f"{res.calibre_branchement} A)" if res.calibre_branchement else "l'abonnement)"), 7, couleur="#555"))
    p.append(f'<line x1="{largeur / 2:.1f}" y1="100" x2="{largeur / 2:.1f}" y2="{haut_entete:.1f}" stroke="#555" stroke-width="2"/>')
    # coffret
    y0 = haut_entete
    p.append(_rect(10, y0, largeur - 20, h_coffret, "#f1f0ec", "#7d7b75", 10, 2))
    libres = 0
    for r in range(n):
        y = y0 + 20 + r * PAS_RANGEE
        p.append(_t(18, y + HAUT_ETIQ + HAUT_APP / 2, f"R{r + 1}", 9, "bold", "start", "#777"))
        p.append(_rect(marge - 4, y + HAUT_ETIQ + HAUT_APP / 2 - 9, largeur_int + 8, 18, "#c9c9c9", "#a5a5a5", 1, 0.8))   # rail DIN
        x = marge
        rangee = rangees[r] if r < len(rangees) else []
        for e in rangee:
            p += _appareil(e, x, y)
            x += e.modules * MODULE
        reste = par - sum(e.modules for e in rangee)
        libres += max(0, reste)
        for k in range(max(0, reste)):                            # obturateurs (emplacements libres)
            p.append(_rect(x + k * MODULE + 1, y + HAUT_ETIQ + 14, MODULE - 2, HAUT_APP - 28, "#e4e3df", "#b8b6b0", 2, 0.8))
    # borniers de neutre et de terre en bas du coffret
    yb = y0 + 20 + n * PAS_RANGEE + 4
    p.append(_rect(marge, yb, largeur_int * 0.45, 16, "#cfe0f5", "#4a7bd0", 2))
    p.append(_t(marge + largeur_int * 0.225, yb + 11.5, "Bornier de neutre", 8, "bold", couleur="#2c4a73"))
    p.append(_rect(marge + largeur_int * 0.55, yb, largeur_int * 0.45, 16, "#d9f0c9", "#3d8b2f", 2))
    p.append(_t(marge + largeur_int * 0.775, yb + 11.5, "Bornier de terre", 8, "bold", couleur="#2b6a20"))
    total = n * par
    pct = round(100 * libres / total) if total else 0
    p.append(_t(largeur / 2, hauteur - 24, f"{n} rangée(s) de {par} modules · {libres} emplacement(s) libre(s), soit {pct} % "
                f"(la norme demande 20 % de réserve)", 9, couleur="#555"))
    p.append(_t(largeur / 2, hauteur - 10, "Couleur des manettes : bleu = différentiel type AC, orange = type A, violet = type F", 9, couleur="#555"))
    p.append("</svg>")
    return "\n".join(p)


# ---------------------------------------------------------------- coffret de communication

def _ports(pieces, liaison: dict | None = None) -> list[tuple[str, str]]:
    """Un connecteur par prise, dans l'ordre des pièces : (genre, pièce). Les prises d'un bâtiment séparé partent de son
    switch : au coffret, seule la liaison en cuivre arrive sur le bandeau."""
    sortie = []
    for genre, attr in (("donnees", "rj45"), ("tv", "tv"), ("poe", "poe")):
        for p in pieces:
            if liaison and getattr(p, "batiment_separe", False):
                continue
            sortie += [(genre, p.nom)] * int(getattr(p, attr) or 0)
    if liaison and liaison.get("type") == "cuivre":
        sortie.append(("liaison", NOM_LIAISON))
    return sortie


NOM_LIAISON = "Bâtiment séparé"


GENRES_PORT = {"donnees": "prise RJ45 (données)", "tv": "prise TV (sur RJ45)", "poe": "appareil PoE (caméra, borne Wi-Fi)",
               "libre": "connecteur libre (réserve)", "box": "liaison vers la box", "liaison": "liaison vers le bâtiment séparé"}


def _abrege(nom: str) -> str:
    """Nom de pièce en 7 lettres au plus : « Chambre Emma » → « Emma », « Salle de bain » → « SdB »."""
    mots = nom.split()
    bas = nom.lower()
    if bas.startswith("salle de bain") or bas.startswith("salle d'eau"):
        return "SdB"
    if bas.startswith("salle de "):
        return mots[-1][:7].capitalize()
    if len(mots) > 1 and mots[0].lower() in ("chambre", "atelier"):
        return mots[1][:7] if mots[0].lower() == "chambre" else "Atelier"
    return mots[0][:7] if mots else ""


COUL_PORT = {"donnees": "#2f62a3", "tv": "#d08a2c", "poe": "#2a8a6e", "libre": "#b9b9b9", "box": "#555", "liaison": "#7b4fa0"}


def _rangee_ports(x, y, nb, etiquettes, largeur_port=22, par_ligne=24, quoi="Connecteur", longueurs=None):
    p = []
    for i in range(nb):
        lig, col = divmod(i, par_ligne)
        genre, nom = etiquettes[i] if i < len(etiquettes) else ("libre", "")
        xx, yy = x + col * (largeur_port + 4), y + lig * 44
        texte = f"{quoi} {i + 1} : {GENRES_PORT[genre]}" + (f" – {nom}" if nom and genre != "box" else "")
        if longueurs and nom in longueurs and genre != "box":
            texte += f" | Câble d'environ {longueurs[nom]:g} m jusqu'à la pièce"
        p.append(f'<g class="appareil" data-detail="{escape(texte, quote=True)}"><title>{escape(texte.replace(" | ", chr(10)))}</title>')
        p.append(_rect(xx, yy, largeur_port, 18, "#2b2b2b", COUL_PORT[genre], 2, 2))
        p.append(_rect(xx + 5, yy + 4, largeur_port - 10, 9, "#111", "#444", 1, 0.5))
        p.append(_t(xx + largeur_port / 2, yy + 27, str(i + 1), 7, "bold", couleur="#444"))
        if nom:
            p.append(_t(xx + largeur_port / 2, yy + 36, _abrege(nom), 5.8, couleur=COUL_PORT[genre]))
        p.append("</g>")
    return p


def svg_coffret(res: ResultatReseau, titre: str = "Coffret de communication") -> str:
    ports = _ports(res.pieces, res.liaison)
    longueurs = {p.nom: p.longueur_m for p in res.pieces}
    if res.liaison:
        longueurs[NOM_LIAISON] = res.liaison["longueur_m"]
    bandeau = res.bandeau or max(len(ports), 8)
    par_ligne = 12 if bandeau <= 12 else 24 if bandeau > 24 else 12
    largeur_int = par_ligne * 26 + 30
    largeur = max(largeur_int + 80, 520)
    xg = (largeur - largeur_int) / 2
    blocs = []
    y = 70
    def bloc(nom, h, contenu, fond="#fafafa", trait="#888"):
        nonlocal y
        blocs.append(_rect(xg, y, largeur_int, h, fond, trait, 6, 1.2))
        blocs.append(_t(xg + 10, y + 15, nom, 9.5, "bold", "start"))
        blocs.extend(contenu(xg, y))
        y += h + 14
    o = res.options
    # arrivée opérateur
    def arrivee(x, yy):
        q = []
        if o.fibre:
            q.append(_rect(x + 14, yy + 24, 110, 40, "#ffffff", "#c9a800", 4, 1.5))
            q.append(_t(x + 69, yy + 42, "DTIo", 10, "bold"))
            q.append(_t(x + 69, yy + 56, "arrivée fibre", 7.5, couleur="#666"))
            q.append(f'<path d="M {x + 124:.1f} {yy + 44:.1f} C {x + 150:.1f} {yy + 44:.1f} {x + 150:.1f} {yy + 70:.1f} {x + 180:.1f} {yy + 70:.1f}" stroke="#e6c200" stroke-width="3" fill="none"/>')
            q.append(_t(x + 186, yy + 73, "fibre de la rue", 7.5, ancre="start", couleur="#8a7400"))
        if o.cuivre:
            q.append(_rect(x + 140, yy + 24, 110, 40, "#ffffff", "#777", 4, 1.5))
            q.append(_t(x + 195, yy + 42, "DTI RJ45", 10, "bold"))
            q.append(_t(x + 195, yy + 56, "arrivée cuivre", 7.5, couleur="#666"))
        if o.parafoudre_electrique and o.cuivre:
            q.append(_rect(x + 266, yy + 24, 80, 40, "#fff3c4", "#b58900", 4, 1.2))
            q.append(_t(x + 306, yy + 48, "Parafoudre tél.", 7.5, "bold"))
        return q
    bloc("Arrivée de l'opérateur", 76, arrivee)
    # bandeau de brassage
    lignes = -(-bandeau // par_ligne)
    bloc(f"Bandeau de brassage · {bandeau} connecteurs RJ45 {o.grade}", 30 + lignes * 44,
         lambda x, yy: _rangee_ports(x + 14, yy + 24, bandeau, ports, par_ligne=par_ligne, quoi="Bandeau, connecteur",
                                     longueurs=longueurs), "#f3f3f3")
    # switch
    nb_sw = res.taille_switch
    sw = [("box", "Box")] + [(g, n) for g, n in ports if g in ("donnees", "poe", "liaison")]
    if res.liaison and res.liaison.get("type") != "cuivre":      # convertisseur fibre ou antenne Wi-Fi : branché au switch
        sw.append(("liaison", NOM_LIAISON))
    lignes_sw = -(-nb_sw // par_ligne)
    bloc(f"Switch {nb_sw} ports" + (f" · {res.poe} PoE (vert)" if res.poe else ""), 30 + lignes_sw * 44,
         lambda x, yy: _rangee_ports(x + 14, yy + 24, nb_sw, sw, par_ligne=par_ligne, quoi="Switch, port"), "#eef2f6", "#5b7aa6")
    # box et répartiteur TV
    def box(x, yy):
        q = [_rect(x + 14, yy + 24, 170, 54, "#ffffff", "#555", 8, 1.5),
             _t(x + 99, yy + 47, "Box internet", 10, "bold"),
             _t(x + 99, yy + 62, "(emplacement)", 7.5, couleur="#666")]
        if res.sorties_tv:
            q += [_rect(x + 200, yy + 24, 150, 54, "#fff6ea", "#d08a2c", 6, 1.5),
                  _t(x + 275, yy + 44, "Répartiteur TV", 9.5, "bold", couleur="#8a5410"),
                  _t(x + 275, yy + 60, f"{res.sorties_tv} sorties RJ45", 8, couleur="#8a5410")]
        return q
    bloc("Box et télévision", 92, box)
    # prises de courant
    def prises(x, yy):
        q = []
        for k in range(3):
            cx = x + 40 + k * 60
            q.append(f'<circle cx="{cx:.1f}" cy="{yy + 44:.1f}" r="16" fill="#fff" stroke="#2f62a3" stroke-width="1.5"/>')
            q.append(f'<circle cx="{cx - 6:.1f}" cy="{yy + 44:.1f}" r="2.6" fill="#2f62a3"/><circle cx="{cx + 6:.1f}" cy="{yy + 44:.1f}" r="2.6" fill="#2f62a3"/>')
        q.append(_t(x + 230, yy + 48, "box · switch · répartiteur TV", 8, ancre="start", couleur="#555"))
        return q
    bloc("Prises de courant", 72, prises)
    hauteur = y + 50
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{largeur:.0f}" height="{hauteur:.0f}" viewBox="0 0 {largeur:.0f} {hauteur:.0f}">',
         _rect(0, 0, largeur, hauteur, "#ffffff", "none", 0),
         _t(largeur / 2, 24, titre, 15, "bold"),
         _rect(xg - 18, 46, largeur_int + 36, y - 46, "#e9e7e2", "#7d7b75", 12, 2)]
    p += blocs
    p.append(_t(largeur / 2, hauteur - 18, "Couleurs des connecteurs : bleu données, orange TV, vert PoE (caméras, bornes Wi-Fi), gris libre",
                9, couleur="#555"))
    p.append("</svg>")
    return "\n".join(p)


# ---------------------------------------------------------------- visionneuse (zoom, déplacement, détail au clic)

def html_zoomable(svg: str, hauteur: int = 680) -> str:
    """Page autonome : molette ou boutons pour zoomer, glisser pour se déplacer, clic sur un appareil ou un connecteur
    pour voir ce qui y est branché."""
    return """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{margin:0;font-family:Segoe UI,Arial,sans-serif}
#vue{position:relative;height:%dpx;overflow:hidden;border:1px solid #ddd;border-radius:8px;background:#fff;cursor:grab;touch-action:none}
#vue.glisse{cursor:grabbing}#plan{position:absolute;left:0;top:0;transform-origin:0 0}
#barre{position:absolute;top:8px;left:8px;display:flex;gap:6px;z-index:2}
#barre button{font-size:16px;min-width:34px;height:32px;border:1px solid #bbb;border-radius:6px;background:#fff;cursor:pointer}
#aide{position:absolute;bottom:8px;left:8px;font-size:12px;color:#666;background:rgba(255,255,255,.85);padding:2px 6px;border-radius:4px}
#detail{position:absolute;top:8px;right:8px;max-width:360px;background:#fffdf3;border:1px solid #d9c88a;border-radius:8px;
padding:10px 12px;font-size:13px;line-height:1.4;box-shadow:0 2px 8px rgba(0,0,0,.15);display:none;z-index:2}
#detail b{display:block;margin-bottom:4px}#detail .x{float:right;cursor:pointer;color:#888;margin-left:8px}
.appareil{cursor:pointer}.appareil:hover rect{filter:brightness(.93)}.choisi rect{stroke:#e74c3c!important;stroke-width:2.5!important}
</style></head><body><div id="vue"><div id="barre"><button id="plus" title="Zoomer">+</button><button id="moins" title="Dézoomer">−</button>
<button id="ajuster" title="Tout voir">⤢</button></div><div id="plan">%s</div><div id="detail"></div>
<div id="aide">Molette ou + / − : zoom · glisser : se déplacer · clic sur un appareil ou un connecteur : ce qui y est branché</div></div>
<script>
const vue=document.getElementById("vue"),plan=document.getElementById("plan"),svg=plan.querySelector("svg"),det=document.getElementById("detail");
const W=+svg.getAttribute("width"),H=+svg.getAttribute("height");let k=1,x=0,y=0;
function appliquer(){plan.style.transform=`translate(${x}px,${y}px) scale(${k})`;}
function ajuster(){k=Math.min(vue.clientWidth/W,vue.clientHeight/H)*0.98;x=(vue.clientWidth-W*k)/2;y=(vue.clientHeight-H*k)/2;appliquer();}
function zoom(f,cx,cy){const nk=Math.min(8,Math.max(0.1,k*f));x=cx-(cx-x)*nk/k;y=cy-(cy-y)*nk/k;k=nk;appliquer();}
vue.addEventListener("wheel",e=>{e.preventDefault();const r=vue.getBoundingClientRect();zoom(e.deltaY<0?1.2:1/1.2,e.clientX-r.left,e.clientY-r.top);},{passive:false});
document.getElementById("plus").onclick=()=>zoom(1.4,vue.clientWidth/2,vue.clientHeight/2);
document.getElementById("moins").onclick=()=>zoom(1/1.4,vue.clientWidth/2,vue.clientHeight/2);
document.getElementById("ajuster").onclick=ajuster;
let depart=null,bouge=false;
vue.addEventListener("pointerdown",e=>{if(e.target.closest("#barre,#detail"))return;depart=[e.clientX-x,e.clientY-y,e.clientX,e.clientY];bouge=false;vue.setPointerCapture(e.pointerId);});
vue.addEventListener("pointermove",e=>{if(!depart)return;if(Math.abs(e.clientX-depart[2])+Math.abs(e.clientY-depart[3])>4){bouge=true;vue.classList.add("glisse");}
if(bouge){x=e.clientX-depart[0];y=e.clientY-depart[1];appliquer();}});
vue.addEventListener("pointerup",e=>{vue.classList.remove("glisse");const d=depart;depart=null;if(!d||bouge)return;
const cible=document.elementsFromPoint(e.clientX,e.clientY).map(n=>n.closest&&n.closest(".appareil")).find(Boolean);montrer(cible);});
function montrer(g){document.querySelectorAll(".choisi").forEach(n=>n.classList.remove("choisi"));
if(!g||!g.dataset.detail){det.style.display="none";return;}g.classList.add("choisi");const l=g.dataset.detail.split(" | ");
det.textContent="";const x_=document.createElement("span");x_.className="x";x_.textContent="✕";x_.onclick=()=>montrer(null);det.append(x_);
const b=document.createElement("b");b.textContent=l[0];det.append(b);for(const t of l.slice(1)){const d=document.createElement("div");d.textContent=t;det.append(d);}
det.style.display="block";}
window.addEventListener("resize",ajuster);ajuster();
</script></body></html>""" % (hauteur, svg)


# ---------------------------------------------------------------- schéma de câblage du tableau

ROUGE, BLEU, VERT, JAUNE, GRIS = "#d0021b", "#1f6fd1", "#2e9b3a", "#f2d200", "#7f8c8d"


def _fil(points, couleur, epaisseur=2.2):
    d = " ".join(f"{'L' if i else 'M'} {x:.1f} {y:.1f}" for i, (x, y) in enumerate(points))
    base = f'<path d="{d}" fill="none" stroke="{couleur}" stroke-width="{epaisseur}" stroke-linejoin="round"/>'
    if couleur == VERT:
        base += f'<path d="{d}" fill="none" stroke="{JAUNE}" stroke-width="{epaisseur}" stroke-dasharray="5 5"/>'
    return base


def _section(table: dict, valeur: float) -> int:
    for k in sorted(table, key=float):
        if float(k) >= valeur:
            return table[k]
    return table[max(table, key=float)]


def svg_cablage(rangees: list[list[Etiquette]], res: Resultat, regles: dict, titre: str = "Câblage du tableau") -> str:
    """Câblage rangée par rangée : arrivée du disjoncteur de branchement sur le bornier de répartition, liaison vers
    chaque interrupteur différentiel, peigne (phase rouge, neutre bleu) vers ses disjoncteurs, câble qui part de chaque
    disjoncteur (phase, neutre, terre vers le bornier de terre), contacteur heures creuses et parafoudre."""
    par = regles["modules_par_rangee"]
    li = regles.get("liaisons", {})
    s_agcp = _section(li.get("agcp_tableau_mm2", {"90": 16}), res.calibre_branchement or 60)
    marge_g, haut_entete = 130, 110
    H_HAUT, H_APP, H_BAS = 64, 96, 150
    pas = H_HAUT + H_APP + H_BAS
    n = max(1, len(rangees), res.rangees or 0)
    rangees = rangees + [[] for _ in range(n - len(rangees))]
    largeur = marge_g + par * MODULE + 40
    hauteur = haut_entete + n * pas + 110
    xN, xL = 46, 60                                                 # barres du bornier de répartition
    coupes = ",".join(f"{haut_entete + r * pas:.0f}" for r in range(1, n + 1))
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{largeur:.0f}" height="{hauteur:.0f}" viewBox="0 0 {largeur:.0f} {hauteur:.0f}" data-coupes="{coupes}">',
         _rect(0, 0, largeur, hauteur, "#ffffff", "none", 0), _t(largeur / 2, 22, titre, 15, "bold")]
    # arrivée du disjoncteur de branchement
    p.append(_rect(18, 36, 150, 40, "#f3f6fa", "#5b7aa6", 6, 1.5))
    p.append(_t(93, 52, "Disjoncteur de branchement", 8.5, "bold", couleur="#2c4a73"))
    p.append(_t(93, 66, f"sortie : {s_agcp} mm² (phase, neutre)", 8, couleur="#2c4a73"))
    y_fin = haut_entete + n * pas - H_BAS + 20
    p.append(_fil([(xN, 76), (xN, y_fin)], BLEU, 4)); p.append(_fil([(xL, 76), (xL, y_fin)], ROUGE, 4))
    p.append(_t(8, 96, "Bornier de", 8, "bold", "start", "#444")); p.append(_t(8, 106, "répartition", 8, "bold", "start", "#444"))
    groupes_vus: set[str] = set()
    for r, rangee in enumerate(rangees):
        y0 = haut_entete + r * pas
        ya, yb = y0 + H_HAUT, y0 + H_HAUT + H_APP                    # haut et bas des appareils
        p.append(_t(largeur - 10, ya + H_APP / 2, f"R{r + 1}", 10, "bold", "end", "#999"))
        x = marge_g
        places = []
        for e in rangee:
            w = e.modules * MODULE
            places.append((e, x, w, x + w * 0.3, x + w * 0.7))       # (étiquette, x, largeur, borne N, borne L)
            x += w
        # peignes : un par groupe (différentiel + ses disjoncteurs) sur la rangée
        for k, grp in enumerate(dict.fromkeys(e.groupe for e, *_ in places if e.groupe)):
            membres = [pl for pl in places if pl[0].groupe == grp and pl[0].role in ("diff", "disj")]
            if not membres:
                continue
            x0 = membres[0][1] + 4
            yp_n, yp_l = ya - 26, ya - 14
            # morceaux de peigne : seulement au-dessus d'appareils voisins (un contacteur coupe le peigne)
            morceaux, cur = [], [membres[0]]
            for pl in membres[1:]:
                if abs(pl[1] - (cur[-1][1] + cur[-1][2])) < 1:
                    cur.append(pl)
                else:
                    morceaux.append(cur); cur = [pl]
            morceaux.append(cur)
            for m in morceaux:
                a, b = m[0][1] + 4, m[-1][1] + m[-1][2] - 4
                p.append(_fil([(a, yp_n), (b, yp_n)], BLEU, 3.5)); p.append(_fil([(a, yp_l), (b, yp_l)], ROUGE, 3.5))
            for m1, m2 in zip(morceaux, morceaux[1:]):          # pont entre deux morceaux, par-dessus l'appareil sauté
                a, b = m1[-1][1] + m1[-1][2] - 4, m2[0][1] + 4
                p.append(_fil([(a, yp_n), (a, yp_n - 10), (b, yp_n - 10), (b, yp_n)], BLEU))
                p.append(_fil([(a + 6, yp_l), (a + 6, yp_n - 16), (b - 6, yp_n - 16), (b - 6, yp_l)], ROUGE))
            for e, xe, w, bn, bl in membres:
                p.append(_fil([(bn, yp_n), (bn, ya)], BLEU)); p.append(_fil([(bl, yp_l), (bl, ya)], ROUGE))
            p.append(_t(x0, yp_n - 6, f"Peigne {grp}", 7.5, "bold", "start", "#555"))
            diff = next((pl for pl in membres if pl[0].role == "diff"), None)
            if diff and grp not in groupes_vus:                   # liaison du bornier vers l'entrée du différentiel (en bas)
                e, xe, w, bn, bl = diff
                s_id = _section(li.get("id_mm2", {"63": 16}), float((e.depart or "40 A").split()[0]))
                yn, yl = yb + 16 + k * 2, yb + 24 + k * 2
                p.append(_fil([(xN, yn), (bn, yn), (bn, yb)], BLEU)); p.append(_fil([(xL, yl), (bl, yl), (bl, yb)], ROUGE))
                p.append(_t(bn + 4, yn - 3, f"entrée {grp} : {s_id} mm²", 7, couleur="#555", ancre="start"))
            elif diff is None and grp in groupes_vus:             # suite d'un groupe commencé à la rangée du dessus
                p.append(_t(x0, ya - 40, f"(peigne relié à {grp} de la rangée précédente par 2 fils de 10 mm²)", 7, couleur="#a14b00", ancre="start"))
            groupes_vus.add(grp)
        # appareils et départs
        for i, (e, xe, w, bn, bl) in enumerate(places):
            detail = escape(" | ".join(e.details), quote=True)
            p.append(f'<g class="appareil" data-detail="{detail}"><title>{escape(chr(10).join(e.details))}</title>')
            fond = {"parafoudre": "#fff3c4", "diff": "#f6f6f6", "contacteur": "#eeeeee"}.get(e.role, "#fbfbfa")
            p.append(_rect(xe + 1, ya, w - 2, H_APP, fond, e.couleur if e.role in ("diff", "disj") else "#8c8c8c", 4, 1.4))
            p.append(_t(xe + w / 2, ya + 34, e.titre.split("·")[0].strip() if e.role == "disj" else e.titre, 8 if w < 40 else 9, "bold"))
            sous = e.titre.split("·")[-1].strip() if e.role == "disj" else {"diff": e.lignes[0] if e.lignes else "", "parafoudre": "",
                                                                           "contacteur": "HC"}.get(e.role, "")
            p.append(_t(xe + w / 2, ya + 50, sous, 7.5))
            if e.role == "contacteur":                           # A1 A2 en haut, entrée et sortie du contact en bas
                hauts = ((xe + w * 0.3, "A1"), (xe + w * 0.7, "A2"))
                bas = [(xe + w * f, "") for f in (0.15, 0.35, 0.65, 0.85)]
            else:
                hauts = ((bn, "N"), (bl, "L"))
                bas = [(bn, ""), (bl, "")]
            for xb, lab in hauts:
                p.append(f'<circle cx="{xb:.1f}" cy="{ya + 6:.1f}" r="3.2" fill="#ddd" stroke="#666" stroke-width="0.8"/>')
                p.append(_t(xb, ya + 20, lab, 6.5, couleur="#777"))
            for xb, _ in bas:
                p.append(f'<circle cx="{xb:.1f}" cy="{yb - 6:.1f}" r="3.2" fill="#ddd" stroke="#666" stroke-width="0.8"/>')
            if e.role == "contacteur":
                p.append(_t(xe + w * 0.25, yb - 14, "entrée", 6.5, couleur="#777")); p.append(_t(xe + w * 0.75, yb - 14, "sortie", 6.5, couleur="#777"))
            p.append("</g>")
            if e.role == "disj" or (e.role == "contacteur"):
                suivant = places[i + 1][0] if i + 1 < len(places) else None
                if e.role == "disj" and suivant is not None and suivant.role == "contacteur":
                    # chauffe-eau : la sortie du disjoncteur va au contact du contacteur
                    _, xc, wc, cn, cl = places[i + 1]
                    p.append(_fil([(bn, yb), (bn, yb + 12), (xc + wc * 0.15, yb + 12), (xc + wc * 0.15, yb)], BLEU))
                    p.append(_fil([(bl, yb), (bl, yb + 18), (xc + wc * 0.35, yb + 18), (xc + wc * 0.35, yb)], ROUGE))
                    continue
                if e.role == "contacteur":
                    bn, bl = xe + w * 0.65, xe + w * 0.85
                    p.append(_t(xe + w / 2, ya - 44, "contact HC du compteur (2 × 1,5 mm²)", 6.5, couleur="#555"))
                    p.append(_fil([(xe + w * 0.3, ya - 40), (xe + w * 0.3, ya + 6)], GRIS)); p.append(_fil([(xe + w * 0.7, ya - 40), (xe + w * 0.7, ya + 6)], GRIS))
                xt = (bn + bl) / 2
                yd = yb + 52
                p.append(_fil([(bn, yb), (bn, yd)], BLEU)); p.append(_fil([(bl, yb), (bl, yd)], ROUGE))
                p.append(_fil([(xt, yb + 26), (xt, yd)], VERT))
                p.append(f'<text x="{xt:.1f}" y="{yd + 6:.1f}" {POLICE} font-size="7.5" text-anchor="end" fill="#333" '
                         f'transform="rotate(-90 {xt:.1f} {yd + 6:.1f})">{escape(e.depart)}</text>')
            elif e.role == "parafoudre":
                p.append(_fil([(xN, ya - 30), (bn, ya - 30), (bn, ya)], BLEU)); p.append(_fil([(xL, ya - 20), (bl, ya - 20), (bl, ya)], ROUGE))
                p.append(_fil([((bn + bl) / 2, yb), ((bn + bl) / 2, yb + 50)], VERT))
                p.append(_t(xe + w / 2, yb + 62, f"terre {li.get('parafoudre_mm2', 6)} mm²", 7, couleur="#2b6a20"))
                p.append(_t(xe + w / 2, ya - 34, f"{li.get('parafoudre_mm2', 6)} mm², 50 cm au plus", 7, couleur="#8a6d00"))
    # bornier de terre
    yt = haut_entete + n * pas + 10
    p.append(_rect(marge_g, yt, par * MODULE, 16, "#d9f0c9", "#3d8b2f", 2))
    p.append(_t(marge_g + par * MODULE / 2, yt + 11.5, "Bornier de terre : le vert-jaune de chaque câble et du parafoudre", 8, "bold", couleur="#2b6a20"))
    p.append(_fil([(marge_g + 10, yt + 16), (marge_g + 10, yt + 46)], VERT, 4))
    p.append(_t(marge_g + 18, yt + 40, f"Terre principale {li.get('terre_principale_mm2', 16)} mm² vers la barrette de mesure puis le piquet de terre",
                8, ancre="start", couleur="#2b6a20"))
    p.append(_t(largeur / 2, hauteur - 12, "Fils : rouge phase · bleu neutre · vert-jaune terre · gris commande HC. Selon la marque, "
                "l'interrupteur différentiel s'alimente par le haut ou par le bas : suivre sa notice.", 8.5, couleur="#555"))
    p.append("</svg>")
    return "\n".join(p)


# ---------------------------------------------------------------- brassage du coffret et câblage des prises RJ45

# Ordre des 8 fils, broche 1 à 8 (vue de la prise : clip en bas, broche 1 à gauche). (couleur, rayé de blanc ?)
T568 = {
    "B": [("orange", True), ("orange", False), ("vert", True), ("bleu", False), ("bleu", True), ("vert", False), ("marron", True), ("marron", False)],
    "A": [("vert", True), ("vert", False), ("orange", True), ("bleu", False), ("bleu", True), ("orange", False), ("marron", True), ("marron", False)],
}
TEINTE = {"orange": "#f08c00", "vert": "#2e9b3a", "bleu": "#1f6fd1", "marron": "#7b4a20"}


def _fil_rj(x, y, couleur, raye, long=120, vertical=True):
    x2, y2 = (x, y + long) if vertical else (x + long, y)
    base = f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{"#ffffff" if raye else TEINTE[couleur]}" stroke-width="7"/>'
    if raye:
        base = (f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#bbb" stroke-width="8"/>'
                f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#ffffff" stroke-width="7"/>'
                f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{TEINTE[couleur]}" stroke-width="7" stroke-dasharray="6 6"/>')
    return base


def svg_rj45(choisi: str = "B") -> str:
    """Les deux façons de câbler une prise RJ45 (T568A et T568B), broche par broche ; celle choisie pour la maison
    en premier. Les deux donnent le même débit : seule compte la même règle partout."""
    choisi = "A" if str(choisi).upper().endswith("A") else "B"
    W, H = 900, 430
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">', _rect(0, 0, W, H, "#ffffff", "none", 0),
         _t(W / 2, 24, "Câbler une prise RJ45 : deux codes de couleurs, T568A et T568B", 14, "bold")]
    for k, norme in enumerate((choisi, "A" if choisi == "B" else "B")):
        x0 = 40 + k * 440
        titre = f"T568{norme}" + ("  (choisi pour cette maison)" if norme == choisi else "  (l'autre code)")
        p.append(_t(x0 + 180, 58, titre, 12, "bold", couleur="#2c4a73" if norme == choisi else "#999"))
        # prise vue de face
        p.append(_rect(x0 + 60, 74, 240, 70, "#f4f4f4", "#666", 8, 1.5))
        for i, (coul, raye) in enumerate(T568[norme]):
            x = x0 + 82 + i * 28
            p.append(_rect(x - 7, 84, 14, 40, "#d9b44a", "#8a6d00", 2, 0.8))           # contact doré
            p.append(_t(x, 138, str(i + 1), 9, "bold"))
            p.append(_fil_rj(x, 150, coul, raye, 110))
            nom = ("blanc-" if raye else "") + coul
            p.append(f'<text x="{x:.1f}" y="{272}" {POLICE} font-size="8.5" text-anchor="end" fill="#333" '
                     f'transform="rotate(-60 {x:.1f} 272)">{escape(nom)}</text>')
        p.append(_t(x0 + 180, 336, "broches 1 à 8, vue de face, clip en bas", 8.5, couleur="#666"))
    notes = ["Les deux codes donnent le même débit. Garder le même partout : prises et bandeau de brassage. Mélanger les deux coupe la liaison.",
             "Les prises Legrand, Schneider, Hager… portent les deux codes imprimés près des contacts : suivre la ligne A ou B.",
             "Ne détorsader les paires que sur 13 mm au plus ; garder la gaine jusqu'au connecteur. Câble blindé : relier la tresse et le fil de",
             "continuité au capot métallique du connecteur. Tester chaque prise avec un testeur RJ45 avant de refermer."]
    for i, n in enumerate(notes):
        p.append(_t(30, 366 + i * 14, n, 9, ancre="start", couleur="#444"))
    p.append("</svg>")
    return "\n".join(p)


def svg_brassage(res: ResultatReseau, titre: str = "Brassage du coffret") -> str:
    """Qui se branche où dans le coffret : chaque connecteur du bandeau, sa prise dans la maison (câble et longueur)
    et l'appareil où le relier par un cordon (port du switch, sortie du répartiteur TV)."""
    ports = _ports(res.pieces, res.liaison)
    longueurs = {p.nom: p.longueur_m for p in res.pieces}
    if res.liaison:
        longueurs[NOM_LIAISON] = res.liaison["longueur_m"]
    n = max(len(ports), 1)
    PAS = 22
    W, H = 980, 130 + n * PAS + 76
    xP, xB, xE = 30, 440, 660
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">', _rect(0, 0, W, H, "#ffffff", "none", 0),
         _t(W / 2, 24, titre, 14, "bold"),
         _t(xP, 60, "Prise dans la maison", 10, "bold", "start"), _t(xP + 300, 60, "Câble", 10, "bold", "start"),
         _t(xB, 60, "Bandeau", 10, "bold", "start"), _t(xE, 60, "Cordon de brassage vers", 10, "bold", "start")]
    sw, tv = 2, 1                                               # port 1 du switch : la box
    y0 = 80
    p.append(_rect(xB - 6, y0 - 14, 60, n * PAS + 12, "#2b2b2b", "#2b2b2b", 4))
    p.append(_rect(xE + 150, y0 - 14, 150, 30, "#eef2f6", "#5b7aa6", 5))
    p.append(_t(xE + 225, y0 + 5, "Switch port 1 ↔ Box", 9, "bold", couleur="#2c4a73"))
    for i, (genre, nom) in enumerate(ports):
        y = y0 + 22 + i * PAS
        c = COUL_PORT[genre]
        p.append(_t(xP, y + 4, f"{nom} – {GENRES_PORT[genre].split(' (')[0]}", 9.5, ancre="start"))
        lg = longueurs.get(nom)
        p.append(f'<line x1="{xP + 250:.1f}" y1="{y:.1f}" x2="{xB:.1f}" y2="{y:.1f}" stroke="{c}" stroke-width="2.4" stroke-dasharray="{"" if genre != "tv" else "6 3"}"/>')
        p.append(_t(xP + 300, y - 4, f"cat. 6A blindé · ≈ {lg:g} m" if lg else "cat. 6A blindé", 8, ancre="start", couleur="#555"))
        p.append(_rect(xB, y - 7, 48, 14, "#111", c, 2, 1.6))
        p.append(_t(xB + 24, y + 4, str(i + 1), 8, "bold", couleur="#fff"))
        if genre in ("donnees", "poe", "liaison"):
            dest, sw = f"Switch port {sw}" + (" (PoE)" if genre == "poe" else ""), sw + 1
        else:
            dest, tv = f"Répartiteur TV, sortie {tv}", tv + 1
        p.append(f'<line x1="{xB + 48:.1f}" y1="{y:.1f}" x2="{xE:.1f}" y2="{y:.1f}" stroke="{c}" stroke-width="2"/>')
        p.append(_t(xE + 6, y + 4, dest, 9.5, ancre="start", couleur=c))
    p.append(_t(W / 2, H - 46, f"Code de câblage T568{res.options.code_rj45} sur toutes les prises et à l'arrière du bandeau.", 9.5, "bold", couleur="#2c4a73"))
    p.append(_t(W / 2, H - 30, "Le câble de chaque prise arrive à l'arrière du bandeau (même numéro des deux côtés) ; à l'avant, un cordon court relie le "
                "connecteur à l'appareil.", 9, couleur="#555"))
    p.append(_t(W / 2, H - 14, "Un connecteur non relié reste libre : il suffit d'ajouter un cordon le jour où la prise sert. Étiqueter chaque prise "
                "avec son numéro de bandeau.", 9, couleur="#555"))
    p.append("</svg>")
    return "\n".join(p)
