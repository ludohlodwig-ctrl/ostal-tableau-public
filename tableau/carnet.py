"""Carnet d'entretien de l'installation : journal des interventions et rappel du test des différentiels.

Sans Streamlit, pour pouvoir le tester. Le carnet est enregistré dans le projet (clé « carnet ») ;
un projet plus ancien, sans carnet, s'ouvre avec un carnet vide.
Les délais sont des repères indicatifs : les fabricants conseillent d'appuyer régulièrement sur le bouton « Test »
de chaque interrupteur différentiel.
"""
from __future__ import annotations

import calendar
import csv
import io
import uuid
from dataclasses import dataclass, field
from datetime import date

TYPES = ["Test des différentiels", "Mesure de terre", "Changement de disjoncteur / différentiel",
         "Ajout ou modification de circuit", "Contrôle / diagnostic", "Autre"]
TYPE_TEST = TYPES[0]
TYPE_TERRE = TYPES[1]

FREQUENCE_DEFAUT_MOIS = 6
FREQUENCE_MIN_MOIS, FREQUENCE_MAX_MOIS = 1, 60
SEUIL_BIENTOT_JOURS = 30
TERRE_REPERE_OHM = 100

A_JOUR, BIENTOT, EN_RETARD = "À jour", "Bientôt", "En retard"

COMMENT_TESTER = ("Pour faire le test : appuie sur le bouton « T » de chaque interrupteur différentiel ; il doit couper "
                  "tout de suite, puis tu le remontes.")
REPERE_TERRE = (f"Repère usuel en France : une résistance de terre inférieure à {TERRE_REPERE_OHM} Ω est conseillée avec des "
                "différentiels 30 mA ; le Consuel regarde aussi cette valeur.")


@dataclass
class Intervention:
    id: str
    date: date
    type: str = "Autre"
    circuit: str = ""                 # circuit ou appareil concerné (facultatif)
    valeur: float | None = None       # valeur mesurée (facultative)
    unite: str = ""
    par: str = ""                     # qui a fait l'intervention
    note: str = ""


@dataclass
class Carnet:
    frequence_mois: int = FREQUENCE_DEFAUT_MOIS
    interventions: list[Intervention] = field(default_factory=list)

    def __bool__(self) -> bool:      # « carnet vide » = aucune intervention
        return bool(self.interventions)


@dataclass
class Rappel:
    dernier: date | None
    prochain: date | None
    statut: str
    jours_restants: int | None        # négatif si en retard
    message: str


# ---------------------------------------------------------------- enregistrement
def _frequence(v) -> int:
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        return FREQUENCE_DEFAUT_MOIS
    return max(FREQUENCE_MIN_MOIS, min(FREQUENCE_MAX_MOIS, n))


def _date(v) -> date | None:
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _nombre(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f and abs(f) != float("inf") else None


def carnet_depuis_dict(d) -> Carnet:
    """Lit le carnet d'un projet. Absent, vide ou abîmé : carnet vide (les lignes illisibles sont ignorées)."""
    if not isinstance(d, dict):
        return Carnet()
    carnet = Carnet(frequence_mois=_frequence(d.get("frequence_mois", FREQUENCE_DEFAUT_MOIS)))
    vus: set[str] = set()
    for l in d.get("interventions") or []:
        if not isinstance(l, dict):
            continue
        jour = _date(l.get("date"))
        if jour is None:
            continue
        ident = str(l.get("id") or "")
        if not ident or ident in vus:
            ident = nouvel_id()
        vus.add(ident)
        type_ = str(l.get("type") or "Autre")
        carnet.interventions.append(Intervention(
            ident, jour, type_ if type_ in TYPES else "Autre", str(l.get("circuit") or "").strip(),
            _nombre(l.get("valeur")), str(l.get("unite") or "").strip(), str(l.get("par") or "").strip(),
            str(l.get("note") or "").strip()))
    return carnet


def carnet_vers_dict(carnet: Carnet) -> dict:
    return {"frequence_mois": carnet.frequence_mois,
            "interventions": [{"id": i.id, "date": i.date.isoformat(), "type": i.type, "circuit": i.circuit,
                               "valeur": i.valeur, "unite": i.unite, "par": i.par, "note": i.note}
                              for i in carnet.interventions]}


# ---------------------------------------------------------------- journal
def nouvel_id() -> str:
    return uuid.uuid4().hex[:8]


def ajouter(carnet: Carnet, jour: date, type_: str, circuit: str = "", valeur: float | None = None,
            unite: str = "", par: str = "", note: str = "") -> Intervention:
    i = Intervention(nouvel_id(), jour, type_ if type_ in TYPES else "Autre", (circuit or "").strip(),
                     _nombre(valeur), (unite or "").strip(), (par or "").strip(), (note or "").strip())
    carnet.interventions.append(i)
    return i


def supprimer(carnet: Carnet, ident: str) -> bool:
    avant = len(carnet.interventions)
    carnet.interventions = [i for i in carnet.interventions if i.id != ident]
    return len(carnet.interventions) < avant


def du_plus_recent(carnet: Carnet) -> list[Intervention]:
    """Du plus récent au plus ancien ; à date égale, la dernière saisie d'abord."""
    ordre = sorted(enumerate(carnet.interventions), key=lambda p: (p[1].date, p[0]), reverse=True)
    return [i for _, i in ordre]


# ---------------------------------------------------------------- test des différentiels
def ajouter_mois(jour: date, mois: int) -> date:
    """Ajoute des mois entiers ; le jour est ramené à la fin du mois si besoin (31 août + 6 mois = 28 ou 29 février)."""
    total = jour.year * 12 + (jour.month - 1) + mois
    annee, m = divmod(total, 12)
    m += 1
    return date(annee, m, min(jour.day, calendar.monthrange(annee, m)[1]))


def dernier_test(carnet: Carnet) -> date | None:
    dates = [i.date for i in carnet.interventions if i.type == TYPE_TEST]
    return max(dates) if dates else None


def prochaine_echeance(dernier: date | None, frequence_mois: int = FREQUENCE_DEFAUT_MOIS) -> date | None:
    return ajouter_mois(dernier, _frequence(frequence_mois)) if dernier else None


def statut(prochain: date | None, aujourdhui: date | None = None) -> str:
    """« En retard » si l'échéance est passée (ou si aucun test n'est enregistré), « Bientôt » à moins de 30 jours,
    sinon « À jour »."""
    if prochain is None:
        return EN_RETARD
    reste = (prochain - (aujourdhui or date.today())).days
    if reste < 0:
        return EN_RETARD
    return BIENTOT if reste < SEUIL_BIENTOT_JOURS else A_JOUR


def rappel_test(carnet: Carnet, aujourdhui: date | None = None) -> Rappel:
    jour = aujourdhui or date.today()
    dernier = dernier_test(carnet)
    prochain = prochaine_echeance(dernier, carnet.frequence_mois)
    if prochain is None:
        return Rappel(None, None, EN_RETARD, None, "Aucun test enregistré : fais le test et note-le dans le carnet.")
    reste = (prochain - jour).days
    if reste < 0:
        msg = f"Le test conseillé était prévu le {prochain:%d/%m/%Y} : il y a {-reste} jour(s)."
    elif reste == 0:
        msg = "Le test est conseillé aujourd'hui."
    else:
        msg = f"Prochain test conseillé le {prochain:%d/%m/%Y}, dans {reste} jour(s)."
    return Rappel(dernier, prochain, statut(prochain, jour), reste, msg)


# ---------------------------------------------------------------- mesure de terre
def derniere_terre(carnet: Carnet) -> Intervention | None:
    """Dernière mesure de terre avec une valeur."""
    mesures = [i for i in du_plus_recent(carnet) if i.type == TYPE_TERRE and i.valeur is not None]
    return mesures[0] if mesures else None


def texte_terre(carnet: Carnet) -> str:
    m = derniere_terre(carnet)
    if m is None:
        return "Aucune mesure de terre enregistrée."
    unite = m.unite or "Ω"
    return f"Dernière mesure : {m.valeur:g} {unite} le {m.date:%d/%m/%Y}."


# ---------------------------------------------------------------- export
def _texte_sur(t: str) -> str:
    """Évite qu'un tableur prenne un texte qui commence par = + - @ pour une formule."""
    return "'" + t if t[:1] in ("=", "+", "-", "@", "\t", "\r") else t


def csv_carnet(carnet: Carnet) -> str:
    """CSV (séparateur « ; », virgule décimale, comme les autres exports Ostal), du plus récent au plus ancien."""
    sortie = io.StringIO()
    w = csv.writer(sortie, delimiter=";", lineterminator="\n")
    w.writerow(["Date", "Type", "Circuit ou appareil", "Valeur mesurée", "Unité", "Fait par", "Note"])
    for i in du_plus_recent(carnet):
        w.writerow([i.date.strftime("%d/%m/%Y"), i.type, _texte_sur(i.circuit),
                    "" if i.valeur is None else f"{i.valeur:g}".replace(".", ","),
                    _texte_sur(i.unite), _texte_sur(i.par), _texte_sur(i.note)])
    return sortie.getvalue()
