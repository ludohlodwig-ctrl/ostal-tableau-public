"""Diagnostic d'un tableau existant : ce qui est dangereux, non conforme ou à améliorer.

On décrit le tableau actuel (questions générales, différentiels, circuits) ; chaque règle produit un constat
classé « Danger », « Non conforme » ou « Conseillé », avec l'action à mener. Ce n'est pas un diagnostic
officiel : seul un diagnostiqueur certifié peut établir l'état de l'installation intérieure d'électricité.
"""
from __future__ import annotations

from dataclasses import dataclass, field

NIVEAUX = ("Danger", "Non conforme", "Conseillé")

# Calibre maximal selon la section (cuivre), pour un disjoncteur et pour un fusible.
MAX_DISJONCTEUR = {1.5: 16, 2.5: 20, 4: 25, 6: 32, 10: 40, 16: 63}
MAX_FUSIBLE = {1.5: 10, 2.5: 16, 4: 20, 6: 32, 10: 40, 16: 50}

USAGES = ["Éclairage", "Prises", "Prises cuisine", "Plaque / cuisinière", "Four", "Lave-linge", "Lave-vaisselle",
          "Sèche-linge", "Chauffe-eau", "Congélateur", "Chauffage", "VMC", "Volets", "Prise extérieure",
          "Recharge véhicule", "Mixte (plusieurs usages)", "Inconnu"]
SPECIALISES = {"Plaque / cuisinière", "Four", "Lave-linge", "Lave-vaisselle", "Sèche-linge", "Chauffe-eau",
               "Congélateur", "Recharge véhicule"}
TYPE_A_EXIGE = {"Plaque / cuisinière", "Lave-linge", "Recharge véhicule"}
# Usage → appareil d'Ostal Tableau (pour proposer un nouveau tableau)
VERS_APPAREIL = {"Éclairage": "eclairage", "Prises": "prises_16", "Prises cuisine": "prises_cuisine",
                 "Plaque / cuisinière": "plaque", "Four": "four", "Lave-linge": "lave_linge",
                 "Lave-vaisselle": "lave_vaisselle", "Sèche-linge": "seche_linge", "Chauffe-eau": "chauffe_eau",
                 "Congélateur": "congelateur", "Chauffage": "chauffage", "VMC": "vmc", "Volets": "volets",
                 "Prise extérieure": "prise_exterieure", "Recharge véhicule": "irve_prise"}


@dataclass
class DiffExistant:
    repere: str
    type: str = "Inconnu"          # AC, A, F, B, Inconnu
    calibre: int = 40
    sensibilite: int = 30          # mA


@dataclass
class CircuitExistant:
    repere: str
    protection: str = "Disjoncteur"   # Disjoncteur ou Fusible
    calibre: int = 16
    section: float = 1.5
    usage: str = "Prises"
    nombre: int = 0                   # prises ou points lumineux
    differentiel: str = "Aucun"       # repère du différentiel en amont
    piece: str = ""


@dataclass
class Constat:
    niveau: str
    sujet: str
    constat: str
    action: str


@dataclass
class Generalites:
    terre: str = "Je ne sais pas"           # Oui / Non / Je ne sais pas
    valeur_terre_ohm: float = 0
    agcp: str = "Oui"                       # disjoncteur de branchement présent
    parties_nues: str = "Non"               # parties sous tension accessibles (cache absent, fils dénudés)
    prises_sans_terre: str = "Non"
    liaison_sdb: str = "Je ne sais pas"     # liaison équipotentielle salle de bain
    parafoudre: str = "Non"
    tableau_fixe: str = "Oui"               # tableau bien fixé, pas de traces d'échauffement


@dataclass
class ResultatDiagnostic:
    constats: list[Constat] = field(default_factory=list)

    def par_niveau(self, niveau: str) -> list[Constat]:
        return [c for c in self.constats if c.niveau == niveau]


def _max_section(table: dict, section: float) -> int | None:
    return table.get(float(section)) if float(section) in table else None


def diagnostiquer(gen: Generalites, diffs: list[DiffExistant], circuits: list[CircuitExistant]) -> ResultatDiagnostic:
    out: list[Constat] = []

    def c(niveau, sujet, constat, action):
        out.append(Constat(niveau, sujet, constat, action))

    # ---------- généralités
    if gen.terre == "Non":
        c("Danger", "Prise de terre", "Pas de prise de terre.",
          "Faire installer une prise de terre (piquet ou boucle) et relier toutes les prises et masses : priorité absolue.")
    elif gen.terre == "Je ne sais pas":
        c("Conseillé", "Prise de terre", "Présence de la terre non vérifiée.",
          "Vérifier la présence du conducteur de terre au tableau et faire mesurer sa valeur.")
    if gen.valeur_terre_ohm and gen.valeur_terre_ohm > 100:
        c("Non conforme", "Prise de terre", f"Résistance de terre de {gen.valeur_terre_ohm:g} Ω (trop élevée).",
          "Améliorer la prise de terre (valeur à viser : 100 Ω au plus avec des différentiels 30 mA, idéalement bien moins).")
    if gen.agcp == "Non":
        c("Danger", "Disjoncteur de branchement", "Pas de disjoncteur général de branchement.",
          "Demander au gestionnaire de réseau (Enedis) la pose ou la mise en conformité du disjoncteur de branchement.")
    if gen.parties_nues == "Oui":
        c("Danger", "Tableau", "Des parties sous tension sont accessibles (cache absent, fils dénudés…).",
          "Couper le courant et remettre les caches / isoler immédiatement ; remplacer le tableau si nécessaire.")
    if gen.prises_sans_terre == "Oui":
        c("Danger", "Prises", "Des prises n'ont pas de borne de terre (ou la terre n'est pas raccordée).",
          "Remplacer par des prises 2P+T raccordées à la terre.")
    if gen.liaison_sdb == "Non":
        c("Non conforme", "Salle de bain", "Pas de liaison équipotentielle dans la salle de bain.",
          "Relier à la terre les canalisations et masses métalliques de la salle de bain (liaison équipotentielle locale).")
    if gen.tableau_fixe == "Non":
        c("Danger", "Tableau", "Tableau mal fixé ou traces d'échauffement.",
          "Faire vérifier le tableau rapidement (serrage des connexions, appareils abîmés).")
    if gen.parafoudre == "Non":
        c("Conseillé", "Parafoudre", "Pas de parafoudre.",
          "Vérifier s'il est obligatoire dans ta zone (foudroiement, ligne aérienne) ; sinon il reste conseillé.")

    # ---------- différentiels
    reperes = {d.repere.strip(): d for d in diffs if d.repere.strip()}
    if not reperes:
        c("Danger", "Différentiels", "Aucun interrupteur différentiel 30 mA.",
          "Installer des interrupteurs différentiels 30 mA (au moins 2, dont un type A) : protection des personnes.")
    for d in reperes.values():
        if d.sensibilite > 30:
            c("Non conforme", f"Différentiel {d.repere}", f"Sensibilité {d.sensibilite} mA (protège les biens, pas les personnes).",
              "Le remplacer par un 30 mA (ou ajouter des 30 mA en aval).")
        if d.type == "Inconnu":
            c("Conseillé", f"Différentiel {d.repere}", "Type non identifié.",
              "Lire le marquage (AC : sinusoïde ; A : sinusoïde + demi-alternance ; F, B) et le renseigner.")
    if reperes and not any(d.type in ("A", "F", "B") for d in reperes.values()):
        c("Non conforme", "Différentiels", "Aucun différentiel de type A.",
          "Ajouter au moins un différentiel 30 mA type A pour la plaque et le lave-linge.")
    for rep, d in reperes.items():
        nb = sum(1 for x in circuits if x.differentiel.strip() == rep)
        if nb > 8:
            c("Non conforme", f"Différentiel {rep}", f"{nb} circuits sur le même différentiel (8 au plus).",
              "Répartir les circuits sur un différentiel supplémentaire.")

    # ---------- circuits
    nb_eclairage = 0
    for x in circuits:
        nom = f"Circuit {x.repere}" + (f" ({x.usage.lower()})" if x.usage else "")
        table = MAX_FUSIBLE if x.protection == "Fusible" else MAX_DISJONCTEUR
        maxi = _max_section(table, x.section)
        if maxi is None:
            c("Conseillé", nom, f"Section {x.section:g} mm² non reconnue.", "Vérifier la section des fils.")
        elif x.calibre > maxi:
            c("Danger", nom, f"{x.protection} {x.calibre} A sur des fils de {x.section:g} mm² (maximum {maxi} A) : "
              f"les fils peuvent chauffer sans que la protection coupe.",
              f"Remplacer par un {x.protection.lower()} de {maxi} A au plus, ou recâbler en section supérieure.")
        if x.protection == "Fusible":
            c("Non conforme", nom, "Protection par fusible.",
              "Remplacer par un disjoncteur divisionnaire (fusibles plus admis en neuf ou rénovation complète).")
        d = reperes.get(x.differentiel.strip())
        if d is None:
            c("Danger", nom, "Circuit sans différentiel 30 mA en amont.",
              "Le raccorder sous un interrupteur différentiel 30 mA.")
        else:
            if d.sensibilite > 30:
                c("Non conforme", nom, f"Protégé seulement par un différentiel {d.sensibilite} mA.",
                  "Le raccorder sous un différentiel 30 mA.")
            if x.usage in TYPE_A_EXIGE and d.type == "AC":
                c("Non conforme", nom, f"{x.usage} sur un différentiel type AC.",
                  "Le déplacer sous un différentiel 30 mA type A (ou F).")
        if x.usage == "Éclairage":
            nb_eclairage += 1
            if x.calibre > 16:
                c("Non conforme", nom, f"Éclairage protégé en {x.calibre} A (16 A au plus).", "Mettre un disjoncteur 16 A (ou 10 A).")
            if x.nombre > 8:
                c("Non conforme", nom, f"{x.nombre} points lumineux (8 au plus par circuit).", "Diviser le circuit en deux.")
        if x.usage == "Prises" and x.nombre:
            limite = 8 if x.section < 2.5 else 12
            if x.nombre > limite:
                c("Non conforme", nom, f"{x.nombre} prises (au plus {limite} en {x.section:g} mm²).",
                  "Diviser le circuit ou recâbler en 2,5 mm² protégé en 20 A.")
        if x.usage == "Prises cuisine" and x.nombre > 6:
            c("Non conforme", nom, f"{x.nombre} prises de cuisine (6 au plus par circuit).", "Diviser le circuit.")
        if x.usage == "Mixte (plusieurs usages)":
            c("Conseillé", nom, "Plusieurs usages sur le même circuit.",
              "Séparer : un circuit par gros appareil (four, lave-linge…), éclairage et prises à part.")
    if circuits and nb_eclairage < 2:
        c("Conseillé", "Éclairage", f"{nb_eclairage} circuit(s) d'éclairage.",
          "Prévoir au moins 2 circuits d'éclairage, sur 2 différentiels différents (pour ne jamais être dans le noir).")

    ordre = {n: i for i, n in enumerate(NIVEAUX)}
    out.sort(key=lambda k: ordre[k.niveau])
    return ResultatDiagnostic(out)


def vers_besoins(circuits: list[CircuitExistant]) -> list[dict]:
    """Lignes du module Électricité reprenant les circuits existants (pour proposer un nouveau tableau)."""
    lignes = []
    for x in circuits:
        cle = VERS_APPAREIL.get(x.usage)
        if not cle:
            continue
        lignes.append({"cle": cle, "piece": x.piece or x.repere, "quantite": max(1, int(x.nombre or 1))})
    return lignes
