"""Ostal Tableau – interface Streamlit.

Lancement : lancer.bat, ou  python -m ostal_tableau.lanceur  (ou streamlit run app.py)
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from tableau import __version__
from tableau.carnet import (TYPES as TYPES_CARNET, COMMENT_TESTER, FREQUENCE_MAX_MOIS,
                            FREQUENCE_MIN_MOIS, REPERE_TERRE, Carnet, ajouter as ajouter_intervention, carnet_depuis_dict,
                            carnet_vers_dict, csv_carnet, du_plus_recent, rappel_test, supprimer as supprimer_intervention,
                            texte_terre, A_JOUR, BIENTOT)
from tableau.chiffrage import POSTES_DEVIS, charger_prix, chiffrer, csv_budget, csv_courses, enregistrer_prix, euros, totaux
from tableau.consuel import avancement, preparer
from tableau.listes import libelle_tableau, repartir_par_tableau, resume_tableau
from tableau.controle import PieceDeclaree, controler
from tableau.diagnostic import (USAGES, CircuitExistant, DiffExistant, Generalites, diagnostiquer, vers_besoins)
from tableau.export import dossier_pdf, etiquettes, etiquettes_pdf, svg_etiquettes
from tableau.moteur import Besoin, calculer_installation, charger_regles, trier_alertes
from tableau.plan import donnees_composant, generer_svg_plan, pieces_du_projet
from tableau.plan_interactif import plan_interactif, preparer_fond
from tableau.renommer import renommer_projet
from tableau.reseau import (OptionsReseau, PieceReseau, calculer_reseau, charger_regles_reseau,
                            generer_svg_reseau)
from tableau.schema import generer_svg
import streamlit.components.v1 as composants
from tableau.vue_face import html_zoomable, svg_brassage, svg_cablage, svg_coffret, svg_rj45, svg_tableau
from tableau.stockage import (copier_sur_disque, dossier_projets, dossier_sauvegardes, enregistrer_projet,
                              lire_projet, lister_projets, mettre_a_la_corbeille, nom_fichier, ranger_document,
                              sauvegarde_prevue, signature)

REGLES = charger_regles()
APPAREILS = REGLES["appareils"]
NOM_VERS_CLE = {v["nom"]: k for k, v in APPAREILS.items() if not v.get("interne")}
CLE_VERS_NOM = {k: v["nom"] for k, v in APPAREILS.items()}
REGLES_RESEAU = charger_regles_reseau()
TYPES_PIECES = list(REGLES_RESEAU["types_pieces"])
FICHIER_PRIX = dossier_projets() / "prix_personnels.json"

COLONNES = ["Tableau", "Pièce", "Appareil", "Quantité", "Circuit", "Puissance (W)", "Longueur (m)"]
EXEMPLE = [
    {"Pièce": "Séjour", "Appareil": "Éclairage", "Quantité": 5, "Longueur (m)": 12},
    {"Pièce": "Chambre 1", "Appareil": "Éclairage", "Quantité": 1, "Circuit": "Lumières chambres", "Longueur (m)": 15},
    {"Pièce": "Chambre 2", "Appareil": "Éclairage", "Quantité": 1, "Circuit": "Lumières chambres", "Longueur (m)": 17},
    {"Pièce": "Chambre 3", "Appareil": "Éclairage", "Quantité": 1, "Circuit": "Lumières chambres", "Longueur (m)": 19},
    {"Pièce": "Séjour", "Appareil": "Prises 16 A (1,5 mm²)", "Quantité": 7, "Longueur (m)": 12},
    {"Pièce": "Chambre 1", "Appareil": "Prises 16 A (1,5 mm²)", "Quantité": 3, "Circuit": "Prises chambres", "Longueur (m)": 15},
    {"Pièce": "Chambre 2", "Appareil": "Prises 16 A (1,5 mm²)", "Quantité": 3, "Circuit": "Prises chambres", "Longueur (m)": 17},
    {"Pièce": "Chambre 3", "Appareil": "Prises 16 A (1,5 mm²)", "Quantité": 2, "Circuit": "Prises chambres", "Longueur (m)": 19},
    {"Pièce": "Cuisine", "Appareil": "Prises plan de travail cuisine", "Quantité": 6, "Longueur (m)": 8},
    {"Pièce": "Cuisine", "Appareil": "Plaque de cuisson / cuisinière", "Puissance (W)": 7200, "Longueur (m)": 8},
    {"Pièce": "Cuisine", "Appareil": "Four", "Longueur (m)": 8},
    {"Pièce": "Cuisine", "Appareil": "Lave-vaisselle", "Longueur (m)": 8},
    {"Pièce": "Buanderie", "Appareil": "Lave-linge", "Longueur (m)": 10},
    {"Pièce": "Buanderie", "Appareil": "Chauffe-eau électrique", "Longueur (m)": 10},
    {"Pièce": "Garage", "Appareil": "Congélateur", "Longueur (m)": 20},
    {"Pièce": "Combles", "Appareil": "VMC", "Longueur (m)": 10},
]
COLONNES_RESEAU = ["Pièce", "Type", "RJ45", "TV", "PoE", "Longueur (m)", "Bâtiment séparé"]
EXEMPLE_RESEAU = [
    {"Pièce": "Séjour", "Type": "Séjour", "RJ45": 2, "TV": 1, "PoE": 0, "Longueur (m)": 12},
    {"Pièce": "Chambre 1", "Type": "Chambre", "RJ45": 1, "TV": 1, "PoE": 0, "Longueur (m)": 15},
    {"Pièce": "Chambre 2", "Type": "Chambre", "RJ45": 1, "TV": 0, "PoE": 0, "Longueur (m)": 17},
    {"Pièce": "Chambre 3", "Type": "Chambre", "RJ45": 2, "TV": 0, "PoE": 0, "Longueur (m)": 19},
    {"Pièce": "Cuisine", "Type": "Cuisine", "RJ45": 1, "TV": 0, "PoE": 0, "Longueur (m)": 8},
    {"Pièce": "Garage", "Type": "Garage / atelier", "RJ45": 0, "TV": 0, "PoE": 1, "Longueur (m)": 20},
    {"Pièce": "Extérieur", "Type": "Extérieur", "RJ45": 0, "TV": 0, "PoE": 2, "Longueur (m)": 25},
]
COLONNES_PIECES = ["Pièce", "Type", "Surface (m²)"]
COLONNES_DIV = ["Nom", "Distance (m)"]
COLONNES_DIFFS = ["Repère", "Type", "Calibre (A)", "Sensibilité (mA)"]
COLONNES_CIRCUITS_EX = ["Repère", "Protection", "Calibre (A)", "Section (mm²)", "Usage", "Nombre", "Différentiel", "Pièce"]
GEN_QUESTIONS = [
    ("terre", "Prise de terre présente ?", ["Oui", "Non", "Je ne sais pas"]),
    ("agcp", "Disjoncteur de branchement (Enedis) présent ?", ["Oui", "Non"]),
    ("parties_nues", "Parties sous tension accessibles (cache absent, fils dénudés) ?", ["Non", "Oui"]),
    ("prises_sans_terre", "Prises sans borne de terre ?", ["Non", "Oui"]),
    ("liaison_sdb", "Liaison équipotentielle dans la salle de bain ?", ["Je ne sais pas", "Oui", "Non"]),
    ("parafoudre", "Parafoudre présent ?", ["Non", "Oui"]),
    ("tableau_fixe", "Tableau bien fixé, sans trace d'échauffement ?", ["Oui", "Non"]),
]
MODULES = {"electricite": "⚡ Électricité", "reseau": "🌐 Réseau multimédia", "pieces": "🏠 Pièces et contrôle",
           "plan": "🗺️ Plan des pièces", "chiffrage": "💶 Chiffrage", "diagnostic": "🔎 Diagnostic de l'existant",
           "consuel": "✅ Préparer le Consuel", "carnet": "🧰 Carnet d'entretien"}

_ICONE = Path(__file__).parent / "assets" / "ostal-tableau.png"
st.set_page_config(page_title="Bordéo Tableau", page_icon=str(_ICONE) if _ICONE.exists() else "⚡", layout="wide")

# Téléphone : la page de Streamlit n'a pas de manifeste ; sans lui, Chrome installe un raccourci avec un nom et une icône
# au hasard (il prenait celle d'Ostal Garage). On ajoute le nôtre (static/, servi par Streamlit sous /app/static/).
import streamlit.components.v1 as _composants
_composants.html("""<script>
try {
  const d = window.parent.document;
  if (!d.querySelector('link[rel="manifest"]')) {
    const l = d.createElement('link'); l.rel = 'manifest'; l.href = '/app/static/manifest.webmanifest'; d.head.appendChild(l);
    const a = d.createElement('link'); a.rel = 'apple-touch-icon'; a.href = '/app/static/icone-192.png'; d.head.appendChild(a);
    const t = d.createElement('meta'); t.name = 'theme-color'; t.content = '#B8860B'; d.head.appendChild(t);
  }
} catch (e) {}
</script>""", height=0)


# ---------------------------------------------------------------- état
def _df(lignes, colonnes, defauts: dict | None = None) -> pd.DataFrame:
    df = pd.DataFrame(lignes or [], columns=colonnes)
    for col, v in (defauts or {}).items():
        if col in df:
            if isinstance(v, str) and df[col].dtype != object:
                df[col] = df[col].astype(object)       # colonne vide lue comme des nombres : pandas refusera bientôt d'y mettre du texte
            df[col] = df[col].fillna(v)
            if isinstance(v, bool):
                df[col] = df[col].astype(bool)      # case à cocher : jamais de valeur vide
    return df


DEFAUTS_RESEAU = {"Bâtiment séparé": False}
DEFAUTS_BESOINS = {"Tableau": "Principal", "Quantité": 1, "Circuit": "", "Puissance (W)": 0, "Longueur (m)": 15}


def init_etat():
    ss = st.session_state
    ss.setdefault("besoins", _df(EXEMPLE, COLONNES, DEFAUTS_BESOINS))
    ss.setdefault("reseau", _df(EXEMPLE_RESEAU, COLONNES_RESEAU, DEFAUTS_RESEAU))
    ss.setdefault("opts_reseau", {"grade": "2TV", "fibre": True, "cuivre": False, "tv_par_rj45": True})
    ss.setdefault("pieces", _df([], COLONNES_PIECES))
    ss.setdefault("divisionnaires", _df([], COLONNES_DIV))
    ss.setdefault("positions", {})
    ss.setdefault("fond", None)
    ss.setdefault("afficher_pieces", True)
    ss.setdefault("plan_main", False)
    ss.setdefault("diag_gen", {k: opts[0] for k, _, opts in GEN_QUESTIONS} | {"valeur_terre_ohm": 0.0})
    ss.setdefault("diag_diffs", _df([], COLONNES_DIFFS))
    ss.setdefault("diag_circuits", _df([], COLONNES_CIRCUITS_EX))
    ss.setdefault("consuel", {"terre": 0.0, "coches": {}})
    ss.setdefault("carnet", Carnet())
    ss.setdefault("nom_projet", "Ma maison")
    ss.setdefault("version", 0)
    ss.setdefault("alimentation_lib", "Monophasé")
    ss.setdefault("tout_a", False)
    ss.setdefault("parafoudre", False)
    ss.setdefault("chauffe_eau_hc", True)
    ss.setdefault("coffret_modules", 13)
    ss.setdefault("reserve_repartie", True)
    ss.setdefault("devis", _df([{"Poste": p, "Montant (€)": 0.0} for p in POSTES_DEVIS], ["Poste", "Montant (€)"]))
    ss.setdefault("boites_derivation", [])            # araignées venues d'Ostal Plan
    ss.setdefault("module", MODULES["electricite"])
    if ss.get("module_suivant"):
        ss.module = ss.pop("module_suivant")

    # Lien venu de la recherche du portail Ostal : ?projet=…&module=…
    if not ss.get("lien_traite"):
        ss.lien_traite = True
        qp = st.query_params
        if qp.get("projet"):
            chemin = next((f for f in lister_projets() if f.stem == qp.get("projet")), None)
            if chemin:
                ss.a_charger = lire_projet(chemin)
        if qp.get("module") in MODULES:
            ss.module = MODULES[qp.get("module")]
        if not ss.get("a_charger"):     # à l'ouverture : le dernier projet enregistré plutôt que l'exemple
            fichiers = [f for f in lister_projets() if f.name != FICHIER_PRIX.name]
            if fichiers:
                ss.a_charger = lire_projet(max(fichiers, key=lambda f: f.stat().st_mtime))

    data = ss.pop("a_charger", None)
    if data:
        ss.nom_projet = data.get("nom", ss.nom_projet)
        ss.besoins = _df(data.get("besoins", []), COLONNES, DEFAUTS_BESOINS)
        ss.reseau = _df(data.get("reseau", []), COLONNES_RESEAU, DEFAUTS_RESEAU)
        ss.opts_reseau.update(data.get("options_reseau", {}))
        pieces = data.get("pieces")
        if pieces is None and data.get("surfaces"):          # projets 0.3 : seulement des surfaces
            pieces = [{"Pièce": k, "Type": "Autre", "Surface (m²)": v} for k, v in data["surfaces"].items()]
        ss.pieces = _df(pieces or [], COLONNES_PIECES)
        ss.divisionnaires = _df(data.get("divisionnaires", []), COLONNES_DIV)
        ss.boites_derivation = list(data.get("boites_derivation") or [])
        ss.tri_besoins = "Par circuit" if data.get("tri_liste") == "circuit" else "Par pièce"
        ss.positions = dict(data.get("positions", {}))
        ss.fond = data.get("fond")
        ss.afficher_pieces = bool(data.get("afficher_pieces", True))
        ss.plan_main = bool(data.get("plan_main", False))
        ss.consuel = {"terre": 0.0, "coches": {}} | dict(data.get("consuel") or {})
        ss.carnet = carnet_depuis_dict(data.get("carnet"))     # projet ancien sans carnet : carnet vide
        ss.pop("carnet_a_supprimer", None)
        diag = data.get("diagnostic") or {}
        ss.diag_gen.update(diag.get("generalites", {}))
        ss.diag_diffs = _df(diag.get("differentiels", []), COLONNES_DIFFS)
        ss.diag_circuits = _df(diag.get("circuits", []), COLONNES_CIRCUITS_EX)
        ss.alimentation_lib = "Triphasé" if data.get("alimentation") == "tri" else "Monophasé"
        ss.tout_a = bool(data.get("tout_type_a", False))
        ss.parafoudre = bool(data.get("parafoudre", False))
        ss.chauffe_eau_hc = bool(data.get("chauffe_eau_hc", True))
        ss.coffret_modules = 18 if data.get("modules_par_rangee") == 18 else 13
        ss.reserve_repartie = bool(data.get("reserve_repartie", True))
        ss.pop("devis_edite", None)
        ss.devis = _df(data.get("devis") or [{"Poste": p, "Montant (€)": 0.0} for p in POSTES_DEVIS],
                       ["Poste", "Montant (€)"], {"Montant (€)": 0.0})
        ss.abonnement_voulu = data.get("abonnement_kva")
        ss.version += 1
        # fichier d'origine : pour repérer une modification faite ailleurs (Ostal Plan)
        ss.fichier = nom_fichier(ss.nom_projet)
        ss.signature = signature(ss.nom_projet)
        ss.pop("confirmer_ecrasement", None)


def _nombre(v, defaut=0.0) -> float:
    try:
        return float(v) if v is not None and v == v else defaut
    except (TypeError, ValueError):
        return defaut


def noms_divisionnaires() -> list[str]:
    noms = [str(n).strip() for n in st.session_state.divisionnaires.get("Nom", []) if str(n).strip() and str(n) != "nan"]
    return [n for n in dict.fromkeys(noms) if n != "Principal"]


def df_vers_besoins(df: pd.DataFrame) -> list[Besoin]:
    besoins = []
    for _, r in df.iterrows():
        nom = r.get("Appareil")
        if not isinstance(nom, str) or nom not in NOM_VERS_CLE:
            continue
        tableau = r.get("Tableau") if isinstance(r.get("Tableau"), str) and r.get("Tableau") else "Principal"
        circuit = r.get("Circuit") if isinstance(r.get("Circuit"), str) else ""
        besoins.append(Besoin(appareil=NOM_VERS_CLE[nom], piece=str(r.get("Pièce") or "").strip() if str(r.get("Pièce")) != "nan" else "",
                              quantite=int(_nombre(r.get("Quantité"), 1) or 1), puissance_w=_nombre(r.get("Puissance (W)")),
                              longueur_m=_nombre(r.get("Longueur (m)"), 15) or 15, tableau=tableau,
                              circuit=circuit.strip()))
    return besoins


def df_vers_pieces_reseau(df: pd.DataFrame) -> list[PieceReseau]:
    pieces = []
    for _, r in df.iterrows():
        nom = str(r.get("Pièce") or "").strip()
        if not nom or nom == "nan":
            continue
        t = r.get("Type") if r.get("Type") in TYPES_PIECES else "Autre"
        separe = r.get("Bâtiment séparé")
        pieces.append(PieceReseau(nom=nom, type=t, rj45=int(_nombre(r.get("RJ45"))), tv=int(_nombre(r.get("TV"))),
                                  poe=int(_nombre(r.get("PoE"))), longueur_m=_nombre(r.get("Longueur (m)"), 15) or 15,
                                  batiment_separe=bool(separe) and str(separe).lower() not in ("nan", "false", "0", "none")))
    return pieces


def pieces_declarees() -> list[PieceDeclaree]:
    out = []
    for _, r in st.session_state.pieces.iterrows():
        nom = str(r.get("Pièce") or "").strip()
        if nom and nom != "nan":
            out.append(PieceDeclaree(nom, r.get("Type") if r.get("Type") in TYPES_PIECES else "Autre", _nombre(r.get("Surface (m²)"))))
    return out


def surfaces() -> dict[str, float]:
    return {p.nom: p.surface for p in pieces_declarees() if p.surface}


def svg_cadre(svg: str):
    import base64
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    st.html(f'<div style="overflow-x:auto;border:1px solid #ddd;border-radius:8px">'
            f'<img alt="schéma" style="max-width:none;display:block" src="data:image/svg+xml;base64,{b64}"></div>')


def calculs():
    """Résultats de tous les modules à partir de l'état courant."""
    divs_uniques, vus = [], set()
    for _, r in st.session_state.divisionnaires.iterrows():
        n = str(r.get("Nom") or "").strip()
        if n and n not in ("nan", "Principal") and n not in vus:
            vus.add(n)
            divs_uniques.append({"nom": n, "distance": _nombre(r.get("Distance (m)"), 20) or 20})
    inst = calculer_installation(df_vers_besoins(st.session_state.besoins), divs_uniques, PARAMS["abonnement"],
                                 PARAMS["tout_a"], PARAMS["parafoudre"], REGLES, PARAMS["alimentation"],
                                 chauffe_eau_hc=PARAMS["hc"])
    o = st.session_state.opts_reseau
    opts = OptionsReseau(grade=o["grade"], fibre=o["fibre"], cuivre=o["cuivre"], tv_par_rj45=o["tv_par_rj45"],
                         parafoudre_electrique=PARAMS["parafoudre"], code_rj45=o.get("code_rj45", "B"),
                         liaison_batiment=o.get("liaison_batiment", "fibre"), longueur_liaison_m=_nombre(o.get("longueur_liaison_m"), 0) or 0)
    res_reseau = calculer_reseau(df_vers_pieces_reseau(st.session_state.reseau), opts, REGLES_RESEAU)
    return inst, res_reseau


def svg_plan_courant(inst, res_reseau) -> str:
    pieces = pieces_du_projet_complet(inst, res_reseau)
    main = st.session_state.plan_main
    return generer_svg_plan(pieces, f"{st.session_state.nom_projet} – plan des pièces", surfaces(),
                            st.session_state.positions if main else None, st.session_state.fond if main else None,
                            st.session_state.afficher_pieces if main else True)


def pieces_du_projet_complet(inst, res_reseau):
    """Pièces de tous les tableaux + réseau (un circuit de divisionnaire garde sa pièce)."""
    pieces = pieces_du_projet(inst["Principal"], REGLES, res_reseau)
    index = {" ".join(p.nom.lower().split()): p for p in pieces}
    for n, r in inst.items():
        if n == "Principal":
            continue
        for p in pieces_du_projet(r, REGLES, None):
            k = " ".join(p.nom.lower().split())
            if k in index:
                index[k].symboles += p.symboles
            else:
                index[k] = p
                pieces.append(p)
    # pas de symbole pour le départ lui-même
    for p in pieces:
        p.symboles = [s for s in p.symboles if s.texte != "Divisionnaire"]
    return [p for p in pieces if p.symboles]


def lire_diagnostic():
    g = st.session_state.diag_gen
    gen = Generalites(**{k: g.get(k, opts[0]) for k, _, opts in GEN_QUESTIONS}, valeur_terre_ohm=_nombre(g.get("valeur_terre_ohm")))
    diffs = [DiffExistant(str(r["Repère"]).strip(), str(r.get("Type") or "Inconnu"), int(_nombre(r.get("Calibre (A)"), 40)),
                          int(_nombre(r.get("Sensibilité (mA)"), 30)))
             for _, r in st.session_state.diag_diffs.iterrows() if str(r.get("Repère") or "").strip() not in ("", "nan")]
    circuits = [CircuitExistant(str(r["Repère"]).strip(), str(r.get("Protection") or "Disjoncteur"),
                                int(_nombre(r.get("Calibre (A)"), 16)), _nombre(r.get("Section (mm²)"), 1.5),
                                str(r.get("Usage") or "Inconnu"), int(_nombre(r.get("Nombre"))),
                                str(r.get("Différentiel") or "Aucun"),
                                str(r.get("Pièce") or "") if str(r.get("Pièce")) != "nan" else "")
                for _, r in st.session_state.diag_circuits.iterrows() if str(r.get("Repère") or "").strip() not in ("", "nan")]
    return gen, diffs, circuits


def devis_courant() -> list[dict]:
    """Gros postes sur devis : la saisie de l'onglet Chiffrage si elle existe, sinon ceux du projet ouvert."""
    ss = st.session_state
    df = ss.get("devis_edite")
    return (df if df is not None else ss.devis).to_dict(orient="records")


def projet_vers_dict(abonnement, tout_a, parafoudre, alimentation) -> dict:
    ss = st.session_state
    return {"nom": ss.nom_projet, "version_logiciel": __version__, "abonnement_kva": abonnement,
            "tout_type_a": tout_a, "parafoudre": parafoudre, "alimentation": alimentation,
            "chauffe_eau_hc": bool(ss.chauffe_eau_hc), "modules_par_rangee": int(ss.coffret_modules), "reserve_repartie": bool(ss.reserve_repartie), "devis": devis_courant(),
            "besoins": ss.besoins.to_dict(orient="records"), "divisionnaires": ss.divisionnaires.to_dict(orient="records"),
            "boites_derivation": ss.boites_derivation,
            "tri_liste": "circuit" if ss.get("tri_besoins") == "Par circuit" else "piece",
            "reseau": ss.reseau.to_dict(orient="records"), "options_reseau": ss.opts_reseau,
            "pieces": ss.pieces.to_dict(orient="records"), "positions": ss.positions, "fond": ss.fond,
            "afficher_pieces": ss.afficher_pieces, "plan_main": ss.plan_main, "consuel": ss.consuel,
            "carnet": carnet_vers_dict(ss.carnet),
            "diagnostic": {"generalites": ss.diag_gen, "differentiels": ss.diag_diffs.to_dict(orient="records"),
                           "circuits": ss.diag_circuits.to_dict(orient="records")}}


init_etat()

# ---------------------------------------------------------------- barre latérale
with st.sidebar:
    st.title("⚡ Bordéo Tableau")
    st.caption(f"Version {__version__} – règles : {REGLES['version_norme']}")
    module = st.radio("Module", list(MODULES.values()), key="module")
    st.session_state.nom_projet = st.text_input("Nom du projet", st.session_state.nom_projet)
    alimentation_lib = st.radio("Alimentation", ["Monophasé", "Triphasé"], horizontal=True, key="alimentation_lib")
    alimentation = "tri" if alimentation_lib == "Triphasé" else "mono"
    choix_kva = [int(k) for k in REGLES["abonnements_kva_tri" if alimentation == "tri" else "abonnements_kva"]]
    # la valeur vit dans session_state["abonnement"] : sans clé, Streamlit la remettait à 9 kVA au réaffichage suivant
    voulu = st.session_state.pop("abonnement_voulu", None)
    if alimentation == "mono" and isinstance(voulu, (int, float)) and voulu > max(choix_kva):
        st.session_state.abonnement_trop_fort = voulu
        voulu = max(choix_kva)
    if voulu in choix_kva:
        st.session_state.abonnement = voulu
    if st.session_state.get("abonnement") not in choix_kva:
        st.session_state.abonnement = choix_kva[min(1, len(choix_kva) - 1)] if alimentation == "mono" else choix_kva[0]
    abonnement = st.selectbox("Abonnement (kVA)", choix_kva, key="abonnement")
    if st.session_state.get("abonnement_trop_fort") and alimentation == "mono":
        st.warning(f"Le projet demandait {st.session_state.abonnement_trop_fort:g} kVA en monophasé : Enedis ne raccorde "
                   f"plus en monophasé au-delà de {max(choix_kva)} kVA. Choisis {max(choix_kva)} kVA (avec délesteur si besoin) "
                   "ou passe en Triphasé, puis enregistre.")
    elif alimentation == "tri":
        st.session_state.pop("abonnement_trop_fort", None)
    tout_a = st.toggle("Tout en différentiels type A", key="tout_a",
                       help="La norme accepte le type AC pour les circuits courants ; "
                            "beaucoup de fabricants conseillent désormais du type A partout.")
    parafoudre = st.toggle("Parafoudre", key="parafoudre",
                           help="Obligatoire ou conseillé selon la zone et le type de raccordement.")
    st.radio("Coffret", [13, 18], key="coffret_modules", horizontal=True,
             format_func=lambda m: f"{m} modules / rangée",
             help="Largeur des rangées du coffret : 13 modules (25 cm de large) ou 18 modules (35,5 cm). Les coffrets "
                  "s'arrêtent à 4 rangées : en 18 modules, un seul coffret de 4 rangées offre 72 places au lieu de 52.")
    st.radio("Réserve", [True, False], key="reserve_repartie", horizontal=True,
             format_func=lambda r: "répartie" if r else "en bas",
             help="Les places libres (20 % au moins) : réparties sur chaque rangée, pour ajouter un circuit à côté de son "
                  "différentiel, ou regroupées dans les dernières rangées.")
    REGLES = {**REGLES, "modules_par_rangee": int(st.session_state.coffret_modules),
              "reserve_repartie": bool(st.session_state.reserve_repartie)}
    hc = st.toggle("Chauffe-eau en heures creuses", key="chauffe_eau_hc",
                   help="Le chauffe-eau chauffe la nuit (contacteur heures creuses) : il ne compte pas dans la pointe du soir.")
    PARAMS = {"abonnement": abonnement, "tout_a": tout_a, "parafoudre": parafoudre, "alimentation": alimentation, "hc": hc}

    st.divider()
    st.subheader("Projets")
    ss_ = st.session_state
    cible = nom_fichier(ss_.nom_projet)
    sig_disque = signature(ss_.nom_projet)
    if ss_.get("fichier") == cible:
        change_ailleurs = sig_disque is not None and sig_disque != ss_.get("signature")
    else:                                   # projet jamais ouvert sous ce nom, mais un fichier existe déjà
        change_ailleurs = sig_disque is not None
    if change_ailleurs:
        st.warning("Le projet enregistré sur le disque a changé depuis que tu l'as ouvert (par exemple par Bordéo Plan). "
                   "Recharge-le pour récupérer ces changements avant d'enregistrer.")
        if st.button("🔄 Recharger depuis le disque", width="stretch"):
            ss_.a_charger = lire_projet(dossier_projets() / f"{cible}.json")
            st.rerun()
    if st.button("💾 Enregistrer", width="stretch"):
        if change_ailleurs and not ss_.get("confirmer_ecrasement"):
            ss_.confirmer_ecrasement = True
            st.rerun()
        else:
            chemin, sauvegarde = enregistrer_projet(projet_vers_dict(abonnement, tout_a, parafoudre, alimentation))
            ss_.fichier, ss_.signature = cible, signature(ss_.nom_projet)
            ss_.pop("confirmer_ecrasement", None)
            st.success(f"Enregistré : {chemin.name}" + (f"\n\nCopie : {sauvegarde.parent}" if sauvegarde else ""))
            if sauvegarde is None and sauvegarde_prevue():
                st.warning("Le projet est enregistré, mais la copie datée n'a pas pu se faire : disque de sauvegarde "
                           "absent, plein ou débranché.")
    if ss_.get("confirmer_ecrasement") and change_ailleurs:
        st.error("Enregistrer maintenant remplacerait les changements faits ailleurs. Clique encore sur "
                 "« Enregistrer » pour écraser quand même, ou recharge le projet.")
    fichiers = [f for f in lister_projets() if f.name != FICHIER_PRIX.name]
    if fichiers:
        choix = st.selectbox("Ouvrir un projet", [f.stem for f in fichiers])
        if st.button("📂 Ouvrir", width="stretch"):
            st.session_state.a_charger = lire_projet(next(f for f in fichiers if f.stem == choix))
            st.rerun()
        if st.button("🗑 Mettre à la corbeille", width="stretch", help="Déplace ce projet dans projets/corbeille (récupérable)"):
            ss_.corbeille_projet = choix
        if ss_.get("corbeille_projet") == choix:
            st.warning(f"Mettre « {choix} » à la corbeille ? Il est déplacé dans projets/corbeille, rien n'est effacé. "
                       "Le projet affiché à l'écran n'est pas modifié.")
            o, n_ = st.columns(2)
            if o.button("Oui, à la corbeille", type="primary", width="stretch"):
                cible = mettre_a_la_corbeille(choix)
                ss_.pop("corbeille_projet", None)
                st.success(f"« {choix} » est dans {cible.parent.name}.")
                st.rerun()
            if n_.button("Annuler", width="stretch"):
                ss_.pop("corbeille_projet", None)
                st.rerun()
    c1, c2 = st.columns(2)
    if c1.button("Exemple", width="stretch", help="Remplit le module affiché avec un exemple"):
        if module == MODULES["electricite"]:
            st.session_state.besoins = _df(EXEMPLE, COLONNES, DEFAUTS_BESOINS)
        elif module == MODULES["reseau"]:
            st.session_state.reseau = _df(EXEMPLE_RESEAU, COLONNES_RESEAU, DEFAUTS_RESEAU)
        st.session_state.version += 1
        st.rerun()
    if c2.button("Vider", width="stretch", help="Vide le module affiché"):
        if module == MODULES["electricite"]:
            st.session_state.besoins = _df([], COLONNES)
            st.session_state.divisionnaires = _df([], COLONNES_DIV)
            st.session_state.boites_derivation = []
        elif module == MODULES["reseau"]:
            st.session_state.reseau = _df([], COLONNES_RESEAU, DEFAUTS_RESEAU)
        elif module == MODULES["pieces"]:
            st.session_state.pieces = _df([], COLONNES_PIECES)
        elif module == MODULES["plan"]:
            st.session_state.positions, st.session_state.fond = {}, None
        elif module == MODULES["diagnostic"]:
            st.session_state.diag_diffs = _df([], COLONNES_DIFFS)
            st.session_state.diag_circuits = _df([], COLONNES_CIRCUITS_EX)
        st.session_state.version += 1
        st.rerun()


# ---------------------------------------------------------------- module électricité
def editeur_besoins(df: pd.DataFrame, tableaux: list[str], defaut: str, cle: str) -> pd.DataFrame:
    return st.data_editor(
        df, num_rows="dynamic", width="stretch", key=cle, hide_index=True,
        column_config={
            "Tableau": st.column_config.SelectboxColumn(
                options=tableaux, default=defaut, width="small",
                help="Change le tableau pour déplacer la ligne : elle passe dans l'autre liste au prochain chargement."),
            "Pièce": st.column_config.TextColumn(width="small"),
            "Appareil": st.column_config.SelectboxColumn(options=list(NOM_VERS_CLE), required=True, width="large"),
            "Quantité": st.column_config.NumberColumn(min_value=1, max_value=100, step=1, default=1),
            "Circuit": st.column_config.TextColumn(
                width="small", help="Facultatif : même nom sur plusieurs lignes = même disjoncteur "
                                    "(ex. « Prises chambres » pour les prises de 3 chambres). Vide = un circuit par ligne."),
            "Puissance (W)": st.column_config.NumberColumn(min_value=0, max_value=50000, step=100, default=0),
            "Longueur (m)": st.column_config.NumberColumn(min_value=1, max_value=200, step=1, default=15),
        },
    )


def editeurs_par_tableau(tableaux: list[str]) -> tuple[pd.DataFrame, dict]:
    """Une liste par tableau (maison, puis chaque divisionnaire) dans des onglets, triée par pièce ou par circuit.

    Chaque éditeur reçoit une copie figée de la liste (prise au chargement ou au changement de tri) : lui renvoyer sa
    propre sortie rejouerait les modifications. Les listes modifiées sont réunies dans ``besoins``. Renvoie aussi une
    zone vide en tête de chaque onglet pour son résumé, remplie une fois le calcul fait."""
    ss = st.session_state
    tri = "circuit" if ss.get("tri_besoins") == "Par circuit" else "piece"
    if ss.get("besoins_figes_v") != (ss.version, tri):
        ss.besoins_figes = repartir_par_tableau(ss.besoins, tableaux, tri)
        ss.besoins_figes_v = (ss.version, tri)
    parts = ss.besoins_figes
    onglets = st.tabs([f"{libelle_tableau(t)} – {len(parts[t])} lignes" for t in tableaux])
    sorties, resumes = [], {}
    for i, (t, onglet) in enumerate(zip(tableaux, onglets)):
        with onglet:
            resumes[t] = st.empty()
            e = editeur_besoins(parts[t], tableaux, t, f"editeur_{ss.version}_{tri}_{i}").copy()
            vide = e["Tableau"].isna() | (e["Tableau"].astype(str).str.strip().isin(["", "nan", "None"]))
            e.loc[vide, "Tableau"] = t                 # ligne ajoutée dans cet onglet
            sorties.append(e)
    return (pd.concat(sorties, ignore_index=True) if sorties else ss.besoins), resumes


def page_electricite():
    st.header(st.session_state.nom_projet)
    with st.expander(f"Tableaux divisionnaires ({len(noms_divisionnaires())})", expanded=bool(noms_divisionnaires())):
        st.caption("Un second tableau (garage, atelier, abri) alimenté depuis le tableau principal. Indique son nom et "
                   "la distance depuis le tableau principal, puis choisis-le dans la colonne « Tableau » des appareils.")
        div = st.data_editor(st.session_state.divisionnaires, num_rows="dynamic", width="stretch",
                             key=f"div_{st.session_state.version}",
                             column_config={"Nom": st.column_config.TextColumn(required=True),
                                            "Distance (m)": st.column_config.NumberColumn(min_value=1, max_value=300, step=1, default=20)})
        st.session_state.divisionnaires = div
    st.markdown("**1. Liste ce qu'il faut protéger**, une ligne par pièce (« Chambre 1 », « Chambre 2 »…). "
                "Quantité = nombre de prises ou de points lumineux. Circuit = même nom sur plusieurs lignes pour les "
                "mettre sur le même disjoncteur. Puissance = 0 pour la valeur par défaut. Longueur = distance tableau → appareil.")
    tableaux = ["Principal"] + noms_divisionnaires()
    resumes = {}
    if len(tableaux) > 1:
        st.radio("Ranger les lignes", ["Par pièce", "Par circuit"], horizontal=True, key="tri_besoins",
                 help="Par pièce : pour vérifier ce qu'il y a dans chaque pièce. Par circuit : les lignes d'un même "
                      "disjoncteur se suivent, pratique pour monter le tableau. Le tri garde tes modifications.")
        edite, resumes = editeurs_par_tableau(tableaux)
    else:
        edite = editeur_besoins(st.session_state.besoins, tableaux, "Principal", f"editeur_{st.session_state.version}")
    st.session_state.besoins = edite
    inst, _ = calculs()
    if resumes:
        parts = repartir_par_tableau(edite, tableaux)
        departs = {c.piece: c for c in inst["Principal"].circuits if c.appareil == "divisionnaire"} if "Principal" in inst else {}
        for t, zone in resumes.items():
            zone.caption(resume_tableau(parts[t], inst.get(t), departs.get(t)))

    st.markdown("**2. Résultat**")
    choix = "Principal"
    if len(inst) > 1:
        choix = st.radio("Tableau affiché", list(inst), horizontal=True,
                         format_func=libelle_tableau)
    res = inst[choix]
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Circuits", len(res.circuits))
    m2.metric("Différentiels", len(res.differentiels))
    m3.metric("Modules", res.modules)
    m4.metric(f"Rangées ({int(st.session_state.coffret_modules)} mod. + 20 %)", res.rangees)
    if choix == "Principal":
        marge = res.abonnement_kva * 1000 * 1.3
        m5.metric("Pointe estimée", f"{res.puissance_pointe_w / 1000:.1f} kW".replace(".", ","),
                  f"abonnement {res.abonnement_kva} kVA", delta_color="off",
                  help="Gros appareils seulement, chacun avec son coefficient d'usage (plaque, four et machines à 60 %, "
                       "pompes à chaleur à 100 %…). Le chauffe-eau n'y est pas s'il est en heures creuses. Chauffage et "
                       "climatisation ne comptent pas ensemble (hiver ou été) : un circuit dont le nom contient « clim » "
                       "compte pour l'été. "
                       + ("Au-delà de l'abonnement + 30 %, le compteur risque de couper." if res.puissance_pointe_w > marge
                          else "Dans les limites de l'abonnement."))
    if res.alimentation == "tri" and res.charges_phases:
        ch = res.charges_phases
        st.caption(f"Charges estimées par phase : L1 {ch['L1']} A · L2 {ch['L2']} A · L3 {ch['L3']} A"
                   + (f" (réglage ≈ {res.calibre_branchement} A par phase)" if res.calibre_branchement else ""))
    if choix != "Principal" and res.circuits:
        st.caption(f"Courant d'emploi estimé de ce tableau : {res.intensite_emploi} A (sert à calculer son départ "
                   f"dans le tableau principal).")

    alertes, infos = trier_alertes(res.alertes)
    onglets = st.tabs(["Schéma unifilaire", "Circuits", "Matériel", "Étiquettes", f"Alertes ({len(alertes)})", "Vue de face", "Câblage"])
    nom = nom_fichier(st.session_state.nom_projet) + ("" if choix == "Principal" else f"_{nom_fichier(choix)}")
    titre = f"{st.session_state.nom_projet} – tableau {libelle_tableau(choix, court=True)}"
    with onglets[0]:
        svg = generer_svg(res, titre)
        svg_cadre(svg)
        st.download_button("Télécharger le schéma (SVG)", svg, file_name=f"{nom}_schema.svg", mime="image/svg+xml")
    with onglets[1]:
        lignes = []
        for d in res.differentiels:
            for c in d.circuits:
                lignes.append({"N°": c.numero, "Différentiel": f"{d.repere} ({d.type} {d.calibre} A"
                               + (f" {d.sensibilite} mA" if d.sensibilite != 30 else "") + ")",
                               "Phase": c.phase or "–", "Circuit": c.libelle,
                               "Pièces": ", ".join(f"{p} ({n})" if n and len(c.par_piece()) > 1 else p
                                                   for p, n in c.par_piece() if p),
                               "Disjoncteur": f"{c.calibre} A" + (" 3P+N" if c.triphase else ""),
                               "Section": f"{c.section:g} mm²", "Longueur": f"{c.longueur_m:g} m",
                               "ΔU": f"{c.chute_tension_pct:.1f} %", "Remarques": " ".join(c.notes)})
        df_c = pd.DataFrame(lignes).sort_values("N°") if lignes else pd.DataFrame()
        st.dataframe(df_c, width="stretch", hide_index=True)
        if lignes:
            st.download_button("Exporter (CSV)", df_c.to_csv(index=False, sep=";").encode("utf-8-sig"),
                               file_name=f"{nom}_circuits.csv", mime="text/csv")
    with onglets[2]:
        df_m = pd.DataFrame(res.materiel)
        st.dataframe(df_m, width="stretch", hide_index=True)
        st.caption("Hors disjoncteur de branchement (fourni par le gestionnaire de réseau), coffret, peignes et borniers "
                   "(voir le module Chiffrage).")
        if not df_m.empty:
            st.download_button("Exporter (CSV)", df_m.to_csv(index=False, sep=";").encode("utf-8-sig"),
                               file_name=f"{nom}_materiel.csv", mime="text/csv")
    with onglets[3]:
        rangees = etiquettes(res, REGLES)
        if rangees:
            st.caption("Aperçu dans l'ordre de montage. Le PDF est à la taille réelle (module de 17,5 mm) : imprimer à 100 %.")
            svg_cadre(svg_etiquettes(rangees, REGLES))
            if st.button("Préparer les étiquettes (PDF)"):
                st.session_state.pdf_etiquettes = (choix, etiquettes_pdf(st.session_state.nom_projet, res, REGLES))
            if st.session_state.get("pdf_etiquettes") and st.session_state.pdf_etiquettes[0] == choix:
                st.download_button("📄 Télécharger les étiquettes", st.session_state.pdf_etiquettes[1],
                                   file_name=f"{nom}_etiquettes.pdf", mime="application/pdf")
        else:
            st.info("Aucun circuit pour l'instant.")
    with onglets[5]:
        rangees_face = etiquettes(res, REGLES)
        if rangees_face:
            st.caption("Le tableau tel qu'il sera monté, rangée par rangée, avec ses étiquettes. Dessin indicatif : "
                       "la forme exacte des appareils dépend de la marque.")
            svg_f = svg_tableau(rangees_face, res, REGLES, titre.replace("schéma unifilaire", "vue de face du tableau"))
            composants.html(html_zoomable(svg_f, 680), height=690)
            st.download_button("Télécharger la vue de face (SVG)", svg_f, file_name=f"{nom}_vue_de_face.svg", mime="image/svg+xml")
        else:
            st.info("Aucun circuit pour l'instant.")
    with onglets[6]:
        rangees_c = etiquettes(res, REGLES)
        if rangees_c:
            st.caption("Qui se raccorde où : arrivée du disjoncteur de branchement sur le bornier de répartition, liaison vers "
                       "chaque interrupteur différentiel, peignes, câble de chaque disjoncteur, contacteur heures creuses, "
                       "parafoudre et terre. Clic sur un appareil : son détail. Sections à vérifier avec la notice des appareils.")
            svg_k = svg_cablage(rangees_c, res, REGLES, titre.replace("schéma unifilaire", "câblage du tableau"))
            composants.html(html_zoomable(svg_k, 700), height=710)
            st.download_button("Télécharger le câblage (SVG)", svg_k, file_name=f"{nom}_cablage.svg", mime="image/svg+xml")
        else:
            st.info("Aucun circuit pour l'instant.")
    with onglets[4]:
        if not alertes:
            st.success("Aucune alerte.")
        for a in alertes:
            st.warning(a)
        for a in infos:
            st.info(a)


# ---------------------------------------------------------------- module réseau
def page_reseau():
    st.header(f"{st.session_state.nom_projet} – réseau multimédia")
    o = st.session_state.opts_reseau
    c1, c2, c3, c4 = st.columns(4)
    grades = list(REGLES_RESEAU["grades"])
    o["grade"] = c1.selectbox("Grade", grades, index=grades.index(o.get("grade", "2TV")),
                              format_func=lambda g: REGLES_RESEAU["grades"][g]["nom"])
    o["fibre"] = c2.toggle("Arrivée fibre", o.get("fibre", True))
    o["cuivre"] = c3.toggle("Arrivée cuivre (ADSL)", o.get("cuivre", False))
    o["tv_par_rj45"] = c4.toggle("TV sur le RJ45", o.get("tv_par_rj45", True),
                                 help="TNT / satellite distribués par le coffret sur les prises RJ45.")
    st.markdown("**1. Pièces et prises.** RJ45 = prises données (PC, console, box TV). TV = prises pour l'antenne "
                "TNT/satellite. PoE = appareils alimentés par le câble (caméra, borne Wi-Fi). Longueur = distance "
                "coffret → pièce. Bâtiment séparé = pièce d'un autre bâtiment (atelier, garage à part) : elle est "
                "desservie par une seule liaison jusqu'à un switch posé là-bas. Utilise les mêmes noms de pièces que "
                "dans le module Électricité.")
    if any(str(v).lower() in ("true", "1") for v in st.session_state.reseau.get("Bâtiment séparé", [])):
        LIAISONS = {"fibre": "Fibre optique enterrée (conseillé)", "cuivre": "Câble Ethernet extérieur enterré",
                    "wifi": "Pont Wi-Fi extérieur"}
        l1, l2 = st.columns([2, 1])
        cles = list(LIAISONS)
        o["liaison_batiment"] = l1.selectbox("Liaison vers le bâtiment séparé", cles, index=cles.index(o.get("liaison_batiment", "fibre")),
                                             format_func=LIAISONS.get)
        o["longueur_liaison_m"] = l2.number_input("Longueur de la liaison (m)", min_value=0.0, max_value=500.0, step=1.0,
                                                  value=float(o.get("longueur_liaison_m") or 0),
                                                  help="Coffret → switch du bâtiment séparé, en suivant la tranchée. 0 = la plus courte "
                                                       "longueur des pièces du bâtiment.")
    edite = st.data_editor(
        st.session_state.reseau, num_rows="dynamic", width="stretch", key=f"editeur_reseau_{st.session_state.version}",
        column_config={
            "Pièce": st.column_config.TextColumn(required=True),
            "Type": st.column_config.SelectboxColumn(options=TYPES_PIECES, required=True, default="Chambre"),
            "RJ45": st.column_config.NumberColumn(min_value=0, max_value=24, step=1, default=1),
            "TV": st.column_config.NumberColumn(min_value=0, max_value=8, step=1, default=0),
            "PoE": st.column_config.NumberColumn(min_value=0, max_value=16, step=1, default=0),
            "Longueur (m)": st.column_config.NumberColumn(min_value=1, max_value=200, step=1, default=15),
            "Bâtiment séparé": st.column_config.CheckboxColumn(default=False,
                                                                help="Pièce d'un autre bâtiment, reliée par une liaison et un switch local."),
        },
    )
    st.session_state.reseau = edite
    _, res = calculs()
    st.markdown("**2. Résultat**")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Connecteurs RJ45", res.ports_total)
    m2.metric("Switch", f"{res.taille_switch} ports")
    m3.metric("Appareils PoE", res.poe)
    m4.metric("Sorties TV", res.sorties_tv)
    onglets = st.tabs(["Schéma", "Coffret", "Brassage", "Prises RJ45", "Matériel", f"Alertes ({len(res.alertes)})", "Conseils"])
    nom = nom_fichier(st.session_state.nom_projet)
    with onglets[0]:
        svg = generer_svg_reseau(res, f"{st.session_state.nom_projet} – réseau multimédia")
        svg_cadre(svg)
        st.download_button("Télécharger le schéma (SVG)", svg, file_name=f"{nom}_reseau.svg", mime="image/svg+xml")
    with onglets[1]:
        svg_c = svg_coffret(res, f"{st.session_state.nom_projet} – coffret de communication")
        composants.html(html_zoomable(svg_c, 620), height=630)
        st.download_button("Télécharger la vue du coffret (SVG)", svg_c, file_name=f"{nom}_coffret.svg", mime="image/svg+xml")
        for item in res.coffret:
            st.markdown(f"- {item}")
    with onglets[2]:
        st.caption("Chaque connecteur du bandeau : la prise qu'il dessert, le câble, et l'appareil où le relier par un cordon.")
        svg_b = svg_brassage(res, f"{st.session_state.nom_projet} – brassage du coffret")
        composants.html(html_zoomable(svg_b, 640), height=650)
        st.download_button("Télécharger le brassage (SVG)", svg_b, file_name=f"{nom}_brassage.svg", mime="image/svg+xml")
    with onglets[3]:
        codes = {"B": "T568B", "A": "T568A"}
        o["code_rj45"] = st.radio("Code de câblage de toutes les prises et du bandeau", list(codes), horizontal=True,
                                  index=list(codes).index(o.get("code_rj45", "B")), format_func=codes.get,
                                  help="Les deux donnent le même débit. Ce qui compte : le même code partout. "
                                       "Les prises portent les deux codes imprimés près des contacts.")
        composants.html(html_zoomable(svg_rj45(o["code_rj45"]), 470), height=480)
    with onglets[4]:
        df_m = pd.DataFrame(res.materiel)
        st.dataframe(df_m, width="stretch", hide_index=True)
        if not df_m.empty:
            st.download_button("Exporter (CSV)", df_m.to_csv(index=False, sep=";").encode("utf-8-sig"),
                               file_name=f"{nom}_reseau_materiel.csv", mime="text/csv")
    with onglets[5]:
        if not res.alertes:
            st.success("Aucune alerte : le minimum réglementaire est respecté.")
        for a in res.alertes:
            st.warning(a)
    with onglets[6]:
        for c in res.conseils:
            st.info(c)


# ---------------------------------------------------------------- pièces et contrôle
def page_pieces():
    st.header(f"{st.session_state.nom_projet} – pièces et contrôle")
    inst, res_reseau = calculs()
    st.markdown("**1. Pièces du logement.** Le nom doit être le même que dans la colonne « Pièce » des modules "
                "Électricité et Réseau. La surface sert au contrôle (séjour, cuisine, petites pièces) et au plan.")
    connues = {" ".join(str(n).lower().split()) for n in st.session_state.pieces.get("Pièce", []) if str(n) != "nan"}
    trouvees = []
    for r in inst.values():
        for c in r.circuits:
            if c.piece and c.appareil != "divisionnaire":
                trouvees.append(c.piece.strip())
    trouvees += [p.nom for p in res_reseau.pieces]
    a_ajouter = [n for n in dict.fromkeys(trouvees) if " ".join(n.lower().split()) not in connues]
    if a_ajouter and st.button(f"➕ Ajouter les {len(a_ajouter)} pièce(s) trouvée(s) dans les modules : {', '.join(a_ajouter[:6])}"
                               + ("…" if len(a_ajouter) > 6 else "")):
        types_reseau = {p.nom: p.type for p in res_reseau.pieces}
        nouvelles = [{"Pièce": n, "Type": types_reseau.get(n, n if n in TYPES_PIECES else "Autre"), "Surface (m²)": 0.0}
                     for n in a_ajouter]
        st.session_state.pieces = pd.concat([st.session_state.pieces, _df(nouvelles, COLONNES_PIECES)], ignore_index=True)
        st.session_state.version += 1
        st.rerun()
    tous_noms = list(dict.fromkeys(
        [str(n).strip() for n in st.session_state.pieces.get("Pièce", [])] + trouvees
        + [str(n).strip() for n in st.session_state.diag_circuits.get("Pièce", [])]))
    tous_noms = [n for n in tous_noms if n and n != "nan"]
    with st.expander("✏️ Renommer une pièce partout"):
        st.caption("Change le nom dans les modules Électricité et Réseau, la liste des pièces, le diagnostic et les "
                   "positions du plan. Si le nouveau nom existe déjà, les deux pièces sont réunies.")
        if tous_noms:
            c1, c2, c3 = st.columns([2, 2, 1])
            ancien = c1.selectbox("Pièce", tous_noms, key=f"ren_a_{st.session_state.version}")
            nouveau = c2.text_input("Nouveau nom", key=f"ren_n_{st.session_state.version}")
            c3.write("")
            if c3.button("Renommer", disabled=not nouveau.strip()):
                ss = st.session_state
                etat = {"besoins": ss.besoins, "reseau": ss.reseau, "pieces": ss.pieces,
                        "diag_circuits": ss.diag_circuits, "positions": ss.positions}
                etat, compte = renommer_projet(etat, ancien, nouveau)
                for k, v in etat.items():
                    ss[k] = v
                ss.version += 1
                ss.message_renommage = (f"« {ancien} » renommée en « {' '.join(nouveau.split())} » "
                                        f"({sum(compte.values())} ligne(s) modifiée(s)). Pense à enregistrer le projet.")
                st.rerun()
        else:
            st.info("Aucune pièce pour l'instant.")
    if st.session_state.get("message_renommage"):
        st.success(st.session_state.pop("message_renommage"))
    edite = st.data_editor(st.session_state.pieces, num_rows="dynamic", width="stretch", key=f"pieces_{st.session_state.version}",
                           column_config={"Pièce": st.column_config.TextColumn(required=True),
                                          "Type": st.column_config.SelectboxColumn(options=TYPES_PIECES, required=True, default="Chambre"),
                                          "Surface (m²)": st.column_config.NumberColumn(min_value=0, max_value=500, step=0.5, default=0.0)})
    st.session_state.pieces = edite

    rc = controler(pieces_declarees(), list(inst.values()), REGLES)
    st.markdown("**2. Contrôle**")
    if not rc.lignes:
        st.info("Ajoute des pièces pour lancer le contrôle.")
    else:
        ok = sum(1 for l in rc.lignes if l.ok)
        st.metric("Pièces conformes au minimum", f"{ok} / {len(rc.lignes)}")
        st.dataframe(pd.DataFrame([{"Pièce": l.piece, "Type": l.type, "Surface": f"{l.surface:g} m²" if l.surface else "–",
                                    "Prises": f"{l.prises} / {l.prises_min}", "Points lumineux": f"{l.points} / {l.points_min}",
                                    "État": "✅" if l.ok else "⚠️", "Remarques": " ; ".join(l.remarques)} for l in rc.lignes]),
                     width="stretch", hide_index=True)
    for t in rc.logement:
        st.warning(t)
    if rc.non_declarees:
        st.info("Pièces présentes dans les circuits mais pas dans la liste ci-dessus : " + ", ".join(rc.non_declarees))
    st.caption("Minimums d'un logement neuf ou entièrement rénové ; ils sont modifiables dans tableau/regles.json "
               "(rubrique minimums_pieces). Les prises RJ45 sont contrôlées dans le module Réseau.")


# ---------------------------------------------------------------- plan
def page_plan():
    st.header(f"{st.session_state.nom_projet} – plan des pièces")
    inst, res_reseau = calculs()
    pieces = pieces_du_projet_complet(inst, res_reseau)
    c1, c2 = st.columns([2, 3])
    st.session_state.plan_main = c1.toggle("Placer les symboles à la main", st.session_state.plan_main,
                                           help="Glisser-déposer chaque prise, point lumineux ou prise réseau ; "
                                                "possible sur une photo ou un scan du plan de la maison.")
    st.caption("Les pièces et les surfaces viennent du module « Pièces et contrôle ».")
    if st.session_state.plan_main:
        a, b, c = st.columns([3, 2, 2])
        fichier = a.file_uploader("Fond de plan (photo ou scan, JPG/PNG)", type=["png", "jpg", "jpeg"],
                                  key=f"fond_{st.session_state.version}")
        if fichier is not None:
            cle = f"{fichier.name}-{fichier.size}"
            if st.session_state.get("fond_cle") != cle:
                try:
                    st.session_state.fond = preparer_fond(fichier.getvalue())
                    st.session_state.fond_cle = cle
                except Exception as e:  # image illisible
                    st.error(f"Image illisible : {e}")
        if st.session_state.fond and b.button("Retirer le fond de plan"):
            st.session_state.fond, st.session_state.fond_cle = None, None
            st.session_state.version += 1
            st.rerun()
        st.session_state.afficher_pieces = c.toggle("Cadres des pièces", st.session_state.afficher_pieces)
        if c.button("Remettre les symboles en place"):
            st.session_state.positions = {}
            st.session_state.version += 1
            st.rerun()
        donnees = donnees_composant(pieces, surfaces(), st.session_state.positions, st.session_state.fond,
                                    st.session_state.afficher_pieces)
        retour = plan_interactif(donnees, st.session_state.positions, key=f"plan_{st.session_state.version}")
        if retour and isinstance(retour.get("positions"), dict) and retour["positions"] != st.session_state.positions:
            st.session_state.positions = retour["positions"]
        st.caption("Pense à « Enregistrer » le projet pour garder les positions et le fond de plan.")
    else:
        svg_cadre(svg_plan_courant(inst, res_reseau))
    st.download_button("Télécharger le plan (SVG)", svg_plan_courant(inst, res_reseau),
                       file_name=f"{nom_fichier(st.session_state.nom_projet)}_plan.svg", mime="image/svg+xml")


# ---------------------------------------------------------------- chiffrage
def page_chiffrage():
    st.header(f"{st.session_state.nom_projet} – chiffrage")
    inst, res_reseau = calculs()
    prix = charger_prix(FICHIER_PRIX)
    avec_reseau = st.toggle("Inclure le réseau multimédia", value=bool(res_reseau.pieces))
    with st.expander("Gros postes sur devis (chauffage, clim, ascenseur…)", expanded=False):
        st.caption("Ces postes ne se chiffrent pas au détail : reporte le montant de ton devis. Un poste à 0 € reste « à saisir ».")
        # le tableau saisi est gardé à part (devis_edite) : réinjecter la sortie dans l'éditeur rejouerait les modifications
        st.session_state.devis_edite = st.data_editor(
            st.session_state.devis, num_rows="dynamic", width="stretch", hide_index=True,
            key=f"devis_editeur_{st.session_state.version}",
            column_config={"Montant (€)": st.column_config.NumberColumn(min_value=0, step=100, format="%.0f")})
    devis = devis_courant()
    lignes = chiffrer(list(inst.values()), res_reseau if avec_reseau else None, APPAREILS, prix, devis,
                      st.session_state.boites_derivation)
    tot = totaux(lignes)
    cols = st.columns(len(tot))
    for col, (k, v) in zip(cols, tot.items()):
        col.metric(k, euros(v))
    st.dataframe(pd.DataFrame([{"Catégorie": l.categorie, "Article": l.designation, "Quantité": f"{l.quantite:g}",
                                "Unité": l.unite, "Prix unitaire": euros(l.prix_unitaire) if l.connu else "à saisir",
                                "Total": euros(l.total)} for l in lignes]), width="stretch", hide_index=True)
    inconnus = [l.designation for l in lignes if not l.connu]
    if inconnus:
        st.warning("Sans prix : " + ", ".join(inconnus))
    nom = nom_fichier(st.session_state.nom_projet)
    c1, c2 = st.columns(2)
    c1.download_button("🛒 Liste de courses (CSV)", csv_courses(lignes), file_name=f"{nom}_liste_de_courses.csv", mime="text/csv")
    c2.download_button("Budget prévisionnel (CSV)", csv_budget(st.session_state.nom_projet, lignes),
                       file_name=f"{nom}_budget_chantier.csv", mime="text/csv",
                       help="Une ligne par catégorie (Logement), à reporter dans Bordéo Budget.")
    st.caption("Prix indicatifs TTC du matériel seul (sans main-d'œuvre, sans le coffret de communication s'il est fourni). "
               "Bordéo Budget n'a pas encore de rubrique « dépenses prévues » : le chiffrage n'y est pas envoyé "
               "automatiquement, pour ne pas fausser le solde.")
    with st.expander("Modifier les prix unitaires"):
        df = pd.DataFrame([{"id": r["id"], "Catégorie": r["categorie"], "Article": r["nom"], "Prix (€)": float(r["prix"]),
                            "Unité": r["unite"]} for r in prix])
        edite = st.data_editor(df, width="stretch", hide_index=True, disabled=["id", "Catégorie", "Article", "Unité"],
                               column_config={"id": None, "Prix (€)": st.column_config.NumberColumn(min_value=0, step=0.5, format="%.2f")},
                               key="prix_editeur")
        if st.button("💾 Enregistrer mes prix"):
            nouveaux = {r["id"]: r["Prix (€)"] for _, r in edite.iterrows()}
            for r in prix:
                r["prix"] = float(nouveaux.get(r["id"], r["prix"]))
            enregistrer_prix(FICHIER_PRIX, prix)
            copie = copier_sur_disque(FICHIER_PRIX.stem, FICHIER_PRIX.read_text(encoding="utf-8"))
            st.session_state.prix_enregistres = "sans_copie" if copie is None and sauvegarde_prevue() else "ok"
            st.rerun()
        etat = st.session_state.pop("prix_enregistres", None)          # affiché après le rechargement de la page
        if etat:
            st.success("Prix enregistrés (utilisés pour tous les projets).")
        if etat == "sans_copie":
            st.warning("La copie datée de tes prix n'a pas pu se faire : disque de sauvegarde absent, plein ou débranché.")


# ---------------------------------------------------------------- diagnostic
def page_diagnostic():
    st.header(f"{st.session_state.nom_projet} – diagnostic de l'existant")
    st.caption("Décris ton tableau actuel pour repérer ce qui est dangereux ou non conforme. Auto-diagnostic indicatif : "
               "il ne remplace pas le diagnostic officiel d'un diagnostiqueur certifié.")
    g = st.session_state.diag_gen
    st.markdown("**1. Questions générales**")
    cols = st.columns(2)
    for i, (cle, question, options) in enumerate(GEN_QUESTIONS):
        actuel = g.get(cle, options[0])
        g[cle] = cols[i % 2].selectbox(question, options, index=options.index(actuel) if actuel in options else 0,
                                       key=f"gen_{cle}_{st.session_state.version}")
    g["valeur_terre_ohm"] = cols[len(GEN_QUESTIONS) % 2].number_input(
        "Résistance de terre mesurée (Ω, 0 si inconnue)", min_value=0.0, max_value=5000.0,
        value=float(_nombre(g.get("valeur_terre_ohm"))), step=1.0, key=f"gen_mesure_terre_{st.session_state.version}")

    st.markdown("**2. Interrupteurs différentiels** (repère comme sur le tableau : ID1, ID2…)")
    diffs = st.data_editor(st.session_state.diag_diffs, num_rows="dynamic", width="stretch", key=f"diag_d_{st.session_state.version}",
                           column_config={"Repère": st.column_config.TextColumn(required=True),
                                          "Type": st.column_config.SelectboxColumn(options=["AC", "A", "F", "B", "Inconnu"], default="Inconnu"),
                                          "Calibre (A)": st.column_config.NumberColumn(min_value=10, max_value=100, step=1, default=40),
                                          "Sensibilité (mA)": st.column_config.SelectboxColumn(options=[10, 30, 300, 500, 650], default=30)})
    st.session_state.diag_diffs = diffs
    reperes = ["Aucun"] + [str(r) for r in diffs.get("Repère", []) if str(r).strip() not in ("", "nan")]

    st.markdown("**3. Circuits** (un par disjoncteur ou fusible)")
    circuits = st.data_editor(st.session_state.diag_circuits, num_rows="dynamic", width="stretch",
                              key=f"diag_c_{st.session_state.version}",
                              column_config={"Repère": st.column_config.TextColumn(required=True),
                                             "Protection": st.column_config.SelectboxColumn(options=["Disjoncteur", "Fusible"], default="Disjoncteur"),
                                             "Calibre (A)": st.column_config.NumberColumn(min_value=1, max_value=63, step=1, default=16),
                                             "Section (mm²)": st.column_config.SelectboxColumn(options=[1.5, 2.5, 4.0, 6.0, 10.0, 16.0], default=1.5),
                                             "Usage": st.column_config.SelectboxColumn(options=USAGES, default="Prises"),
                                             "Nombre": st.column_config.NumberColumn(min_value=0, max_value=50, step=1, default=0,
                                                                                     help="Nombre de prises ou de points lumineux"),
                                             "Différentiel": st.column_config.SelectboxColumn(options=reperes, default="Aucun"),
                                             "Pièce": st.column_config.TextColumn()})
    st.session_state.diag_circuits = circuits

    gen, d_ex, c_ex = lire_diagnostic()
    st.markdown("**4. Résultat**")
    if not d_ex and not c_ex:
        # rien de saisi : maison neuve, ou tableau existant pas encore décrit (sinon « aucun différentiel » serait un faux danger)
        st.info("Aucun différentiel ni circuit existant saisi : pas de diagnostic. Ce module sert pour un logement qui a déjà "
                "une installation (rénovation, achat). Pour une maison neuve, il n'y a rien à faire ici : le nouveau tableau "
                "se prépare dans le module Électricité.")
        return
    r = diagnostiquer(gen, d_ex, c_ex)
    n_d, n_nc, n_c = (len(r.par_niveau(n)) for n in ("Danger", "Non conforme", "Conseillé"))
    m1, m2, m3 = st.columns(3)
    m1.metric("🔴 Dangers", n_d)
    m2.metric("🟠 Non-conformités", n_nc)
    m3.metric("🔵 Conseils", n_c)
    if not r.constats:
        st.success("Rien à signaler d'après ce qui a été saisi.")
    for k in r.constats:
        texte = f"**{k.sujet}** — {k.constat}  \n➜ {k.action}"
        {"Danger": st.error, "Non conforme": st.warning, "Conseillé": st.info}[k.niveau](texte)
    if r.constats:
        st.download_button("Exporter le diagnostic (CSV)",
                           pd.DataFrame([{"Niveau": k.niveau, "Sujet": k.sujet, "Constat": k.constat, "Action": k.action}
                                         for k in r.constats]).to_csv(index=False, sep=";").encode("utf-8-sig"),
                           file_name=f"{nom_fichier(st.session_state.nom_projet)}_diagnostic.csv", mime="text/csv")
    lignes = vers_besoins(c_ex)
    if lignes:
        st.divider()
        st.markdown("**5. Refaire le tableau**")
        st.caption("Reprend les circuits décrits (usage, pièce, nombre) dans le module Électricité pour calculer un "
                   "tableau neuf et conforme. Les lignes actuelles du module Électricité seront remplacées.")
        confirmer = st.checkbox("Je veux remplacer les appareils du module Électricité")
        if st.button("⚡ Créer le nouveau tableau", disabled=not confirmer):
            st.session_state.besoins = _df([{"Tableau": "Principal", "Pièce": l["piece"], "Appareil": CLE_VERS_NOM[l["cle"]],
                                             "Quantité": l["quantite"], "Puissance (W)": 0, "Longueur (m)": 15} for l in lignes],
                                           COLONNES, DEFAUTS_BESOINS)
            st.session_state.version += 1
            st.session_state.module_suivant = MODULES["electricite"]
            st.rerun()


def points_consuel(inst, res_reseau):
    rc = controler(pieces_declarees(), list(inst.values()), REGLES)
    return preparer(inst, rc, res_reseau, _nombre(st.session_state.consuel.get("terre")))


def page_consuel():
    st.header(f"{st.session_state.nom_projet} – préparer le Consuel")
    st.caption("Points regardés par l'inspecteur lors de la visite (systématique quand on a fait les travaux soi-même). "
               "Les points marqués « auto » sont vérifiés à partir du projet ; coche les autres après vérification sur place. "
               "Liste indicative : elle ne garantit pas l'obtention de l'attestation.")
    inst, res_reseau = calculs()
    c = st.session_state.consuel
    c["terre"] = st.number_input("Résistance de la prise de terre mesurée (Ω, 0 si pas encore mesurée)", min_value=0.0,
                                 max_value=5000.0, value=float(_nombre(c.get("terre"))), step=1.0,
                                 key=f"consuel_terre_{st.session_state.version}")
    points = points_consuel(inst, res_reseau)
    faits, total = avancement(points, c["coches"])
    st.progress(faits / total if total else 0, text=f"{faits} point(s) prêts sur {total}")
    categorie = None
    for p in points:
        if p.categorie != categorie:
            categorie = p.categorie
            st.markdown(f"**{categorie}**")
        if p.auto is None:
            c["coches"][p.id] = st.checkbox(p.texte, value=bool(c["coches"].get(p.id)),
                                            key=f"consuel_{p.id}_{st.session_state.version}", help=p.conseil or None)
            if p.conseil and not c["coches"][p.id]:
                st.caption(f"↳ {p.conseil}")
        else:
            marque = "✅" if p.auto else "❌"
            st.markdown(f"{marque} {p.texte} <span style='color:#888'>(auto)</span>", unsafe_allow_html=True)
            if p.detail and (not p.auto or p.id == "terre_valeur"):
                st.caption(f"↳ {p.detail}" + (f" — {p.conseil}" if p.conseil else ""))
    restants = [p for p in points if (p.auto is False) or (p.auto is None and not c["coches"].get(p.id))]
    st.download_button("Exporter la liste (CSV)",
                       pd.DataFrame([{"Rubrique": p.categorie, "Point": p.texte,
                                      "État": ("OK" if p.auto else "À corriger") if p.auto is not None
                                      else ("Vérifié" if c["coches"].get(p.id) else "À vérifier"),
                                      "Détail": p.detail} for p in points]).to_csv(index=False, sep=";").encode("utf-8-sig"),
                       file_name=f"{nom_fichier(st.session_state.nom_projet)}_consuel.csv", mime="text/csv")
    if not restants:
        st.success("Tout est prêt pour la visite. Demande l'attestation jaune sur consuel.com environ 3 semaines avant "
                   "le raccordement souhaité.")
    st.caption("Pense à « Enregistrer » le projet pour garder les cases cochées.")


def page_carnet():
    ss = st.session_state
    carnet = ss.carnet
    st.header(f"{ss.nom_projet} – carnet d'entretien")
    st.caption("Garde la trace des tests, mesures et travaux faits sur l'installation. Le carnet est enregistré avec le "
               "projet : pense à « Enregistrer ».")

    # ---- rappel du test des différentiels
    st.markdown("**Test des différentiels**")
    carnet.frequence_mois = int(st.number_input("Test conseillé tous les (mois)", min_value=FREQUENCE_MIN_MOIS,
                                                max_value=FREQUENCE_MAX_MOIS, value=int(carnet.frequence_mois), step=1,
                                                key=f"carnet_frequence_{ss.version}",
                                                help="Repère indicatif : 6 mois par défaut. Les fabricants conseillent d'appuyer "
                                                     "régulièrement sur le bouton « Test » de chaque interrupteur différentiel."))
    rappel = rappel_test(carnet)
    c1, c2, c3 = st.columns(3)
    c1.metric("Dernier test", f"{rappel.dernier:%d/%m/%Y}" if rappel.dernier else "aucun")
    c2.metric("Prochain conseillé", f"{rappel.prochain:%d/%m/%Y}" if rappel.prochain else "–")
    c3.metric("Statut", rappel.statut)
    (st.success if rappel.statut == A_JOUR else st.warning if rappel.statut == BIENTOT else st.error)(rappel.message)
    st.caption(COMMENT_TESTER)

    # ---- mesure de terre
    st.markdown("**Prise de terre**")
    st.write(texte_terre(carnet))
    st.caption(REPERE_TERRE)

    # ---- ajout
    st.markdown("**Ajouter une intervention**")
    with st.form(f"carnet_ajout_{ss.version}", clear_on_submit=True):
        f1, f2 = st.columns(2)
        jour = f1.date_input("Date", value=date.today(), max_value=date.today(), format="DD/MM/YYYY")
        type_ = f2.selectbox("Type", TYPES_CARNET)
        f3, f4, f5 = st.columns([3, 2, 1])
        circuit = f3.text_input("Circuit ou appareil concerné (facultatif)")
        valeur = f4.number_input("Valeur mesurée (0 = aucune)", min_value=0.0, max_value=100000.0, value=0.0, step=1.0)
        unite = f5.text_input("Unité", value="Ω")
        f6, f7 = st.columns([1, 2])
        par = f6.text_input("Fait par")
        note = f7.text_input("Note")
        if st.form_submit_button("➕ Ajouter au carnet"):
            ajouter_intervention(carnet, jour, type_, circuit, valeur if valeur > 0 else None, unite if valeur > 0 else "",
                                 par, note)
            st.rerun()

    # ---- journal
    st.markdown(f"**Journal ({len(carnet.interventions)})**")
    if not carnet.interventions:
        st.info("Aucune intervention pour le moment.")
    for i in du_plus_recent(carnet):
        a, b = st.columns([8, 1])
        valeur_txt = f" – {i.valeur:g} {i.unite}".rstrip() if i.valeur is not None else ""
        a.markdown(f"**{i.date:%d/%m/%Y}** · {i.type}" + (f" · {i.circuit}" if i.circuit else "") + valeur_txt
                   + (f" · par {i.par}" if i.par else ""))
        if i.note:
            a.caption(i.note)
        if b.button("🗑️", key=f"carnet_suppr_{i.id}", help="Supprimer cette ligne"):
            ss.carnet_a_supprimer = i.id
            st.rerun()
    a_supprimer = next((i for i in carnet.interventions if i.id == ss.get("carnet_a_supprimer")), None)
    if a_supprimer:
        st.warning(f"Supprimer l'intervention du {a_supprimer.date:%d/%m/%Y} ({a_supprimer.type}) ? "
                   "Elle sera retirée du carnet à l'enregistrement.")
        o, n = st.columns(2)
        if o.button("Oui, supprimer", type="primary"):
            supprimer_intervention(carnet, a_supprimer.id)
            ss.pop("carnet_a_supprimer", None)
            st.rerun()
        if n.button("Annuler"):
            ss.pop("carnet_a_supprimer", None)
            st.rerun()
    st.download_button("Exporter le carnet (CSV)", csv_carnet(carnet).encode("utf-8-sig"),
                       file_name=f"{nom_fichier(ss.nom_projet)}_carnet.csv", mime="text/csv", disabled=not carnet.interventions)


PAGES = {MODULES["carnet"]: page_carnet, MODULES["consuel"]: page_consuel, MODULES["electricite"]: page_electricite, MODULES["reseau"]: page_reseau, MODULES["pieces"]: page_pieces,
         MODULES["plan"]: page_plan, MODULES["chiffrage"]: page_chiffrage, MODULES["diagnostic"]: page_diagnostic}
PAGES[module]()

# ---------------------------------------------------------------- dossier PDF (après la saisie du tour)
with st.sidebar:
    st.divider()
    st.subheader("Dossier complet")
    if st.button("📄 Préparer le dossier PDF", width="stretch",
                 help="Tableaux, contrôle des pièces, réseau, plan, chiffrage et diagnostic dans un seul PDF"):
        try:
            inst, res_reseau = calculs()
            avec_reseau = bool(res_reseau.pieces)
            svgs = {n: generer_svg(r, f"{st.session_state.nom_projet} – tableau {libelle_tableau(n, court=True)}")
                    for n, r in inst.items()}
            rc = controler(pieces_declarees(), list(inst.values()), REGLES)
            lignes = chiffrer(list(inst.values()), res_reseau if avec_reseau else None, APPAREILS, charger_prix(FICHIER_PRIX),
                              devis_courant(), st.session_state.boites_derivation)
            gen, d_ex, c_ex = lire_diagnostic()
            diag = diagnostiquer(gen, d_ex, c_ex) if c_ex or d_ex else None
            pts = points_consuel(inst, res_reseau)
            pdf = dossier_pdf(st.session_state.nom_projet, inst, REGLES, svgs,
                              res_reseau if avec_reseau else None,
                              generer_svg_reseau(res_reseau, "Réseau multimédia") if avec_reseau else None,
                              svg_plan_courant(inst, res_reseau), rc if rc.lignes else None,
                              (lignes, totaux(lignes)), diag, (pts, st.session_state.consuel["coches"]),
                              st.session_state.carnet)
            st.session_state.pdf_dossier = pdf
            range_ = ranger_document(st.session_state.nom_projet, pdf)
            st.session_state.pdf_range = str(range_) if range_ else ""
        except Exception as e:  # police manquante, etc.
            st.session_state.pdf_dossier = None
            st.error(f"PDF impossible : {e}")
    if st.session_state.get("pdf_dossier"):
        st.download_button("⬇️ Télécharger le dossier", st.session_state.pdf_dossier,
                           file_name=f"{nom_fichier(st.session_state.nom_projet)}_dossier.pdf",
                           mime="application/pdf", width="stretch")
        if st.session_state.get("pdf_range"):
            st.caption(f"Copie rangée dans {st.session_state.pdf_range}")
    sauv = dossier_sauvegardes()
    st.caption("Sauvegardes : " + (str(sauv) if sauv else "disque D: absent (projets gardés dans le dossier du logiciel)"))

st.divider()
st.caption("⚠️ Outil d'aide à la préparation. Il ne remplace ni le texte de la norme NF C 15-100, "
           "ni les notices des fabricants, ni le contrôle du Consuel. Les règles sont modifiables dans "
           "tableau/regles.json, tableau/reseau.json et tableau/prix.json.")
