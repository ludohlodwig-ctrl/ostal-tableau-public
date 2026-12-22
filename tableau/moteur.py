"""Moteur de calcul d'Ostal Tableau.

À partir d'une liste de besoins (appareils à protéger), il déduit :
  - les circuits (calibre du disjoncteur, section du câble),
  - la répartition sur les interrupteurs différentiels (type et calibre),
  - en triphasé : la répartition des circuits sur les phases L1, L2, L3,
  - la liste du matériel et le nombre de rangées du tableau,
  - les alertes (cas non standard, chute de tension, limites dépassées).

Toutes les valeurs viennent de regles.json : le code ne contient aucune valeur de norme.
"""
from __future__ import annotations

import itertools
import json
import math
from dataclasses import dataclass, field, asdict
from pathlib import Path

CHEMIN_REGLES = Path(__file__).with_name("regles.json")

# Hiérarchie des types de différentiel : un type « fort » couvre les types plus faibles.
FORCE_DIFF = {"AC": 0, "A": 1, "F": 2, "B": 3}
PHASES = ("L1", "L2", "L3")
RACINE3 = math.sqrt(3)


def charger_regles(chemin: Path | str = CHEMIN_REGLES) -> dict:
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


@dataclass
class Besoin:
    appareil: str                 # clé dans regles["appareils"]
    piece: str = ""
    quantite: int = 1             # nombre de prises / points lumineux (circuits partagés)
    puissance_w: float = 0        # 0 = puissance par défaut de l'appareil
    longueur_m: float = 15        # longueur du câble tableau → appareil
    libelle: str = ""
    tableau: str = "Principal"    # tableau qui alimente l'appareil (principal ou divisionnaire)
    circuit: str = ""             # nom de circuit commun : les lignes qui le partagent vont sur le même disjoncteur


@dataclass
class Depart:
    """Alimentation d'un tableau divisionnaire depuis le tableau principal."""
    nom: str
    intensite: float              # courant d'emploi estimé (par phase en triphasé)
    longueur_m: float
    triphase: bool = False


@dataclass
class Circuit:
    numero: int
    libelle: str
    appareil: str
    piece: str
    calibre: int
    section: float
    diff_requis: str
    id_dedie: bool
    intensite_estimee: float
    puissance_w: float
    longueur_m: float
    chute_tension_pct: float
    triphase: bool = False
    phase: str = ""               # "L1" / "L2" / "L3" / "Tri" ; vide en monophasé
    quantite: int = 0             # prises ou points lumineux du circuit (0 = appareil unique)
    notes: list[str] = field(default_factory=list)
    repartition: list = field(default_factory=list)   # [(pièce, quantité)] quand le circuit dessert plusieurs pièces
    nom_circuit: str = ""         # nom donné par l'utilisateur (colonne « Circuit »), ex. « Clim gainable »

    def par_piece(self) -> list[tuple[str, int]]:
        """Pièces desservies et nombre de prises / points dans chacune."""
        return [tuple(x) for x in self.repartition] if self.repartition else [(self.piece, self.quantite)]


@dataclass
class Differentiel:
    repere: str
    type: str
    calibre: int
    circuits: list[Circuit] = field(default_factory=list)
    dedie: bool = False
    tetrapolaire: bool = False
    phase: str = ""
    sensibilite: int = 30         # mA
    selectif: bool = False        # type S (retardé), en tête d'un départ divisionnaire

    @property
    def charge_estimee(self) -> float:
        return round(sum(c.intensite_estimee for c in self.circuits), 1)


@dataclass
class Resultat:
    differentiels: list[Differentiel]
    circuits: list[Circuit]
    materiel: list[dict]
    modules: int
    rangees: int
    alertes: list[str]
    abonnement_kva: int
    calibre_branchement: int
    parafoudre: bool
    alimentation: str = "mono"
    charges_phases: dict[str, float] = field(default_factory=dict)
    nom_tableau: str = "Principal"
    intensite_emploi: float = 0.0  # courant d'emploi estimé du tableau (pour son départ s'il est divisionnaire)
    puissance_pointe_w: float = 0.0  # puissance foisonnée estimée en pointe (gros appareils seulement)
    delestables: list[str] = field(default_factory=list)  # appareils à couper en priorité par un délesteur


# ---------------------------------------------------------------- calculs unitaires

def calibre_pour_intensite(i: float, regles: dict) -> int | None:
    """Plus petit calibre normalisé >= intensité. None si hors tableau."""
    for c in regles["calibres_disponibles"]:
        if c >= i:
            return c
    return None


def chute_tension_pct(i: float, longueur: float, section: float, regles: dict, triphase: bool = False) -> float:
    """Chute de tension (approximation résistive, cos φ = 1).
    Monophasé : 2·ρ·L·I/S rapporté à 230 V. Triphasé : √3·ρ·L·I/S rapporté à 400 V."""
    rho = regles["resistivite_cuivre"]
    if triphase:
        du = RACINE3 * rho * longueur * i / section
        u = regles.get("tension_tri", 400)
    else:
        du = 2 * rho * longueur * i / section
        u = regles["tension_mono"]
    return round(du / u * 100, 2)


def ajuster_section(i: float, longueur: float, section: float, famille: str, regles: dict, triphase: bool = False):
    """Augmente la section si la chute de tension dépasse la limite. Retourne (section, chute, note)."""
    limite = regles["chute_tension_max_pct"]["eclairage" if famille == "eclairage" else "autres"]
    chute = chute_tension_pct(i, longueur, section, regles, triphase)
    if chute <= limite:
        return section, chute, None
    for s in regles["sections_disponibles"]:
        if s <= section:
            continue
        ch = chute_tension_pct(i, longueur, s, regles, triphase)
        if ch <= limite:
            note = (f"Section augmentée de {section:g} à {s:g} mm² à cause de la longueur "
                    f"({longueur:g} m) : chute de tension {chute:.1f} % > {limite} %.")
            return s, ch, note
    return section, chute, (f"Chute de tension {chute:.1f} % > {limite} % même en "
                            f"{regles['sections_disponibles'][-1]:g} mm² : rapprocher l'appareil "
                            f"ou prévoir un tableau divisionnaire.")


def trier_alertes(alertes: list[str]) -> tuple[list[str], list[str]]:
    """Sépare les vraies alertes des simples informations.

    Une section passée à 2,5 mm² à cause de la longueur est déjà comptée dans la liste du matériel et se pose
    comme d'habitude : c'est une information. Une section de 4 mm² ou plus sur des prises reste une alerte, avec le
    conseil de la boîte de dérivation (la plupart des prises n'acceptent pas plus de 2,5 mm²)."""
    vraies, infos = [], []
    for a in alertes:
        if (a.startswith("Calibres des différentiels estimés") or a.startswith("Interrupteurs différentiels d'au moins")
                or ("Section augmentée" in a and "à 2.5 mm²" in a)):
            infos.append(a)
        elif "Section augmentée" in a and "Prises" in a:
            vraies.append(a + " La plupart des prises n'acceptent que 2,5 mm² : tirer ce câble jusqu'à une boîte de "
                              "dérivation, puis 2,5 mm² vers chaque prise.")
        else:
            vraies.append(a)
    return vraies, infos


def intensite(puissance: float, regles: dict, triphase: bool) -> float:
    """Intensité (par phase en triphasé) pour une puissance donnée, cos φ = 1."""
    if triphase:
        return puissance / (RACINE3 * regles.get("tension_tri", 400))
    return puissance / regles["tension_mono"]


def calibre_branchement(kva: int, regles: dict, alimentation: str) -> int:
    """Réglage du disjoncteur de branchement (A, par phase en triphasé)."""
    if alimentation == "tri":
        return math.ceil(kva * 1000 / (RACINE3 * regles.get("tension_tri", 400)))
    return regles["abonnements_kva"].get(str(kva), 0)


# ---------------------------------------------------------------- besoins → circuits

def besoins_vers_circuits(besoins: list[Besoin], regles: dict, alertes: list[str], alimentation: str = "mono") -> list[Circuit]:
    circuits: list[Circuit] = []
    u = regles["tension_mono"]

    def ajouter(b: Besoin, libelle, calibre, section, puissance, i_est, ap, notes, i_chute=None, quantite=0):
        famille = ap.get("famille", "autres")
        tri = bool(ap.get("triphase"))
        if i_chute is None:
            i_chute = intensite(puissance, regles, tri) if puissance else calibre
        section, chute, note_chute = ajuster_section(i_chute, b.longueur_m, section, famille, regles, tri)
        if note_chute:
            notes = notes + [note_chute]
            alertes.append(f"{libelle} : {note_chute}")
        circuits.append(Circuit(
            numero=0, libelle=libelle, appareil=b.appareil, piece=b.piece,
            calibre=calibre, section=section, diff_requis=ap["diff"],
            id_dedie=bool(ap.get("id_dedie")), intensite_estimee=round(i_est, 1),
            puissance_w=puissance, longueur_m=b.longueur_m, chute_tension_pct=chute,
            triphase=tri, phase="Tri" if tri else "", quantite=quantite, notes=notes,
            nom_circuit=str(getattr(b, "circuit", "") or ""),
        ))

    def traiter(b: Besoin, repartition: list | None = None):
        ap = regles["appareils"].get(b.appareil)
        if ap is None:
            alertes.append(f"Appareil inconnu « {b.appareil} » ignoré.")
            return
        avant = len(circuits)
        base = b.libelle or (f"{ap['nom']} – {b.piece}" if b.piece else ap["nom"])
        notes = [ap["note"]] if ap.get("note") else []
        mode = ap["mode"]
        tri = bool(ap.get("triphase"))
        if tri and alimentation != "tri":
            alertes.append(f"{base} : appareil triphasé alors que l'installation est en monophasé → ignoré. "
                           f"Passer l'alimentation en triphasé ou choisir la version monophasée.")
            return

        if mode == "partage":
            q = max(1, int(b.quantite))
            maxi = ap["max_points"]
            n = math.ceil(q / maxi)
            if n > 1:
                alertes.append(f"{base} : {q} {ap['unite']} > {maxi} par circuit → découpé en {n} circuits.")
            restant = q
            for k in range(n):
                nb = min(maxi, restant)
                restant -= nb
                lib = f"{base} ({nb} {ap['unite']})" + (f" [{k + 1}/{n}]" if n > 1 else "")
                i_est = ap["calibre"] * ap.get("facteur", 0.3)
                ppp = ap.get("puissance_par_point")
                i_chute = min(ap["calibre"], nb * ppp / u) if ppp else None
                ajouter(b, lib, ap["calibre"], ap["section"], 0, i_est, ap, notes, i_chute, quantite=nb)

        elif mode == "specialise":
            p = b.puissance_w or ap.get("puissance_defaut", 0)
            calibre, section = ap["calibre"], ap["section"]
            i = intensite(p, regles, tri) if p else calibre
            if i > calibre:
                c2 = calibre_pour_intensite(i, regles)
                if c2 is None:
                    alertes.append(f"{base} : {p:.0f} W ({i:.1f} A) dépasse les calibres prévus → cas hors standard, voir un professionnel.")
                    return
                notes = notes + [f"Puissance {p:.0f} W ({i:.1f} A) > {calibre} A standard : calibre porté à {c2} A."]
                alertes.append(f"{base} : puissance supérieure au standard, calibre porté à {c2} A. Vérifier la notice.")
                calibre, section = c2, max(section, regles["section_par_calibre"][str(c2)])
            ajouter(b, base, calibre, section, p, i * ap.get("facteur", 1.0), ap, notes)

        elif mode == "chauffage":
            p = b.puissance_w or ap.get("puissance_defaut", 0)
            ligne = next((l for l in regles["chauffage_par_puissance"] if p <= l[0]), None)
            if ligne is None:
                alertes.append(f"{base} : {p:.0f} W dépasse le maximum d'un circuit de chauffage → répartir sur plusieurs circuits.")
                return
            _, calibre, section = ligne
            ajouter(b, f"{base} ({p:.0f} W)", calibre, section, p, p / u, ap, notes)

        elif mode == "puissance":
            p = b.puissance_w or ap.get("puissance_defaut", 0)
            i = intensite(p, regles, tri)
            calibre = calibre_pour_intensite(i, regles)
            if calibre is None:
                conseil = "" if tri else " (triphasé ?)"
                alertes.append(f"{base} : {p:.0f} W ({i:.1f} A) hors tableau → cas non standard{conseil}, voir un professionnel.")
                return
            section = regles["section_par_calibre"][str(calibre)]
            ajouter(b, f"{base} ({p:.0f} W)", calibre, section, p, i, ap, notes)
        else:
            alertes.append(f"{base} : mode de calcul « {mode} » inconnu.")
        if repartition:
            for c in circuits[avant:]:
                c.repartition = list(repartition)

    def traiter_groupe(nom: str, lignes: list[Besoin]):
        """Lignes regroupées sur un même circuit (colonne « Circuit »)."""
        ap = regles["appareils"].get(lignes[0].appareil)
        cles = {b.appareil for b in lignes}
        apps = [regles["appareils"].get(k) for k in cles]
        if ap is None or any(a is None for a in apps):
            for b in lignes:
                traiter(b)
            return
        modes = {a["mode"] for a in apps}
        meme_calibre = len({a.get("calibre") for a in apps}) == 1
        if len(cles) > 1 and not (modes == {"partage"} and meme_calibre and len({a.get("famille") for a in apps}) == 1):
            alertes.append(f"Circuit « {nom} » : appareils de nature différente → regroupement ignoré, un circuit par ligne.")
            for b in lignes:
                traiter(b)
            return
        pieces = ", ".join(dict.fromkeys(b.piece for b in lignes if b.piece)) or nom
        longueur = max(b.longueur_m for b in lignes)
        mode = ap["mode"]
        if mode == "partage":
            maxi = ap["max_points"]
            # remplissage : chaque pièce reste entière sur un circuit tant que c'est possible
            bacs: list[list[list]] = []
            for b in lignes:
                reste = max(1, int(b.quantite))
                while reste:
                    part = min(reste, maxi)
                    bac = next((x for x in bacs if sum(q for _, q, _ in x) + part <= maxi), None)
                    if bac is None:
                        bac = []
                        bacs.append(bac)
                    bac.append([b.piece or nom, part, b.longueur_m])
                    reste -= part
            if len(bacs) > 1:
                total = sum(max(1, int(b.quantite)) for b in lignes)
                alertes.append(f"Circuit « {nom} » : {total} {ap['unite']} > {maxi} par circuit → réparti sur {len(bacs)} circuits.")
            for k, bac in enumerate(bacs):
                q = sum(x[1] for x in bac)
                rep: dict[str, int] = {}
                for piece, n, _ in bac:
                    rep[piece] = rep.get(piece, 0) + n
                lib = f"{ap['nom']} – {nom} ({q} {ap['unite']})" + (f" [{k + 1}/{len(bacs)}]" if len(bacs) > 1 else "")
                synth = Besoin(lignes[0].appareil, ", ".join(rep), q, 0, max(x[2] for x in bac), lib, lignes[0].tableau)
                avant = len(circuits)
                traiter(synth)
                for c in circuits[avant:]:
                    c.repartition = [(p_, n_) for p_, n_ in rep.items()]
                    c.libelle = lib
        elif mode == "chauffage" or ap.get("regroupable"):
            puissance = sum(b.puissance_w or ap.get("puissance_defaut", 0) for b in lignes)
            synth = Besoin(lignes[0].appareil, pieces, 1, puissance, longueur, f"{ap['nom']} – {nom}", lignes[0].tableau)
            traiter(synth, [(b.piece or nom, 1) for b in lignes])
        else:
            alertes.append(f"Circuit « {nom} » : « {ap['nom']} » demande un circuit par appareil → regroupement ignoré.")
            for b in lignes:
                traiter(b)

    groupes: dict[str, list[Besoin]] = {}
    for b in besoins:
        cle = " ".join((b.circuit or "").lower().split())
        if cle:
            groupes.setdefault(cle, []).append(b)
    faits = set()
    for b in besoins:
        cle = " ".join((b.circuit or "").lower().split())
        if not cle or len(groupes[cle]) == 1:
            traiter(b)
        elif cle not in faits:
            faits.add(cle)
            traiter_groupe(b.circuit.strip(), groupes[cle])

    for n, c in enumerate(circuits, start=1):
        c.numero = n
    return circuits


def circuits_departs(departs: list[Depart], regles: dict, alertes: list[str], depuis: int) -> list[Circuit]:
    """Un circuit par tableau divisionnaire : calibre selon le courant d'emploi, section selon calibre et longueur."""
    ap = regles["appareils"]["divisionnaire"]
    limite = regles.get("chute_max_depart_pct", 2)
    sortie = []
    for k, dep in enumerate(departs):
        ib = max(dep.intensite, 1.0)
        calibre = calibre_pour_intensite(max(ib, regles.get("calibre_min_depart", 20)), regles)
        if calibre is None:
            alertes.append(f"Départ « {dep.nom} » : {ib:.0f} A estimés, au-delà des calibres prévus → passer en triphasé "
                           f"ou voir un professionnel.")
            continue
        section = regles["section_par_calibre"][str(calibre)]
        # chute de tension calculée au calibre (pire cas), limitée pour laisser de la marge aux circuits en aval
        chute = chute_tension_pct(calibre, dep.longueur_m, section, regles, dep.triphase)
        notes = [ap["note"], f"Courant d'emploi estimé : {ib:.1f} A."]
        if chute > limite:
            for s2 in regles["sections_disponibles"]:
                if s2 > section and chute_tension_pct(calibre, dep.longueur_m, s2, regles, dep.triphase) <= limite:
                    notes.append(f"Section portée de {section:g} à {s2:g} mm² (longueur {dep.longueur_m:g} m, "
                                 f"chute limitée à {limite} % pour garder de la marge en aval).")
                    section = s2
                    break
            else:
                alertes.append(f"Départ « {dep.nom} » : chute de tension trop forte même en "
                               f"{regles['sections_disponibles'][-1]:g} mm² → rapprocher le tableau.")
            chute = chute_tension_pct(calibre, dep.longueur_m, section, regles, dep.triphase)
        sortie.append(Circuit(
            numero=depuis + k + 1, libelle=f"Tableau {dep.nom}", appareil="divisionnaire", piece=dep.nom,
            calibre=calibre, section=section, diff_requis=ap["diff"], id_dedie=True,
            intensite_estimee=round(ib, 1), puissance_w=0, longueur_m=dep.longueur_m,
            chute_tension_pct=chute, triphase=dep.triphase, phase="Tri" if dep.triphase else "", notes=notes))
    return sortie


# ---------------------------------------------------------------- répartition sur les différentiels

def _famille(c: Circuit, regles: dict) -> str:
    return regles["appareils"][c.appareil].get("famille", "autres")


def repartir(circuits: list[Circuit], regles: dict, tout_type_a: bool, alertes: list[str]) -> list[Differentiel]:
    maxi = regles["max_circuits_par_id"]
    ids: list[Differentiel] = []

    def type_effectif(t: str) -> str:
        return "A" if (tout_type_a and t == "AC") else t

    # 1) Circuits qui demandent un différentiel dédié (recharge VE…)
    normaux, triphases = [], []
    for c in circuits:
        if c.id_dedie:
            ap = regles["appareils"].get(c.appareil, {})
            ids.append(Differentiel(repere="", type=type_effectif(c.diff_requis), calibre=0, circuits=[c],
                                    dedie=True, tetrapolaire=c.triphase,
                                    sensibilite=int(ap.get("sensibilite_id", 30)), selectif=bool(ap.get("selectif"))))
        elif c.triphase:
            triphases.append(c)
        else:
            normaux.append(c)

    # 2) Circuits triphasés : sur un ou plusieurs différentiels tétrapolaires
    tetra: list[Differentiel] = []
    if triphases:
        t = max((type_effectif(c.diff_requis) for c in triphases), key=lambda x: FORCE_DIFF[x])
        for k in range(0, len(triphases), maxi):
            tetra.append(Differentiel(repere="", type=t, calibre=0, circuits=triphases[k:k + maxi], tetrapolaire=True))

    # 3) Nombre de différentiels monophasés par type, du plus exigeant au moins exigeant
    partages: list[Differentiel] = []
    par_type: dict[str, list[Circuit]] = {}
    for c in normaux:
        par_type.setdefault(type_effectif(c.diff_requis), []).append(c)
    for t in sorted(par_type, key=lambda x: -FORCE_DIFF[x]):
        n = math.ceil(len(par_type[t]) / maxi)
        partages += [Differentiel(repere="", type=t, calibre=0) for _ in range(n)]

    if normaux:
        # Minimum réglementaire de différentiels (et au moins un type A)
        trente = [d for d in ids if d.sensibilite <= 30] + tetra      # un 300 mA de départ ne compte pas
        if not any(d.type in ("A", "F", "B") for d in partages + trente):
            partages.insert(0, Differentiel(repere="", type="A", calibre=0))
        while len(partages) + len(trente) < regles["min_id"] or len(partages) < 1:
            partages.append(Differentiel(repere="", type=type_effectif("AC"), calibre=0))

    # 4) Placement : d'abord les plus exigeants, puis l'éclairage réparti en alternance,
    #    puis le reste sur le différentiel compatible le moins chargé.
    def compatibles(c):
        req = FORCE_DIFF[type_effectif(c.diff_requis)]
        return [d for d in partages if FORCE_DIFF[d.type] >= req and len(d.circuits) < maxi]

    def cle_tri(c):
        return (-FORCE_DIFF[type_effectif(c.diff_requis)], 0 if _famille(c, regles) == "eclairage" else 1, -c.intensite_estimee)

    def nb_eclairage(d):
        return sum(1 for x in d.circuits if _famille(x, regles) == "eclairage")

    for c in sorted(normaux, key=cle_tri):
        cands = compatibles(c)
        if not cands:
            d = Differentiel(repere="", type=type_effectif(c.diff_requis), calibre=0)
            partages.append(d)
            cands = [d]
        if _famille(c, regles) == "eclairage":
            choix = min(cands, key=lambda d: (nb_eclairage(d), FORCE_DIFF[d.type], len(d.circuits)))
        else:
            choix = min(cands, key=lambda d: (FORCE_DIFF[d.type], d.charge_estimee, len(d.circuits)))
        choix.circuits.append(c)

    partages = [d for d in partages if d.circuits]
    for d in partages:
        d.circuits.sort(key=lambda c: c.numero)
    tous = tetra + partages + ids

    # 5) Calibre des différentiels (estimation)
    for k, d in enumerate(tous, start=1):
        d.repere = f"ID{k}"
        if d.dedie:
            cal = d.circuits[0].calibre
            d.calibre = next((x for x in regles["calibres_id"] if x >= cal), regles["calibres_id"][-1])
        else:
            charge = d.charge_estimee
            d.calibre = next((x for x in regles["calibres_id"] if x >= charge), None) or regles["calibres_id"][-1]
            if charge > regles["calibres_id"][-1]:
                alertes.append(f"{d.repere} : charge estimée {charge} A > {regles['calibres_id'][-1]} A → ajouter un différentiel et répartir.")

    if sum(1 for c in circuits if _famille(c, regles) == "eclairage") < 2:
        alertes.append("Moins de 2 circuits d'éclairage : la norme en demande au moins 2 par logement.")
    return tous


def equilibrer_phases(ids: list[Differentiel], regles: dict, alertes: list[str]) -> dict[str, float]:
    """Triphasé : chaque différentiel monophasé est placé sur la phase la moins chargée.
    Les circuits triphasés chargent les trois phases de la même façon."""
    charges = {p: 0.0 for p in PHASES}
    for d in ids:
        if d.tetrapolaire:
            d.phase = "Tri"
            for c in d.circuits:
                c.phase = "Tri"
                for p in PHASES:
                    charges[p] += c.intensite_estimee
    for d in sorted((d for d in ids if not d.tetrapolaire), key=lambda d: -d.charge_estimee):
        p = min(PHASES, key=lambda x: charges[x])
        d.phase = p
        for c in d.circuits:
            c.phase = p
        charges[p] += d.charge_estimee
    charges = {p: round(v, 1) for p, v in charges.items()}
    haut, bas = max(charges.values()), min(charges.values())
    if haut and (haut - bas) / haut * 100 > regles.get("desequilibre_max_pct", 30):
        alertes.append(f"Phases déséquilibrées (L1 {charges['L1']} A, L2 {charges['L2']} A, L3 {charges['L3']} A) : "
                       f"déplacer des circuits d'un différentiel à l'autre pour mieux répartir.")
    return charges


# ---------------------------------------------------------------- matériel et encombrement

def materiel_et_modules(ids: list[Differentiel], circuits: list[Circuit], regles: dict, parafoudre: bool,
                        alimentation: str = "mono", tete: bool = False):
    mod = regles.get("modules", {})
    lignes: dict[tuple, int] = {}

    def add(designation, ref, nb=1, modules=0):
        cle = (designation, ref, modules)
        lignes[cle] = lignes.get(cle, 0) + nb

    if tete:
        add("Interrupteur-sectionneur de tête" + (" 4P" if alimentation == "tri" else " 2P"), "40 A ou 63 A",
            1, mod.get("tete_divisionnaire", 2) * (2 if alimentation == "tri" else 1))

    for d in ids:
        type_ = f"type {d.type}" + (" sélectif (S)" if d.selectif else "")
        if d.tetrapolaire:
            add(f"Interrupteur différentiel 4P {d.sensibilite} mA {type_}", f"{d.calibre} A", 1, mod.get("id_4p", 4))
        else:
            add(f"Interrupteur différentiel 2P {d.sensibilite} mA {type_}", f"{d.calibre} A", 1, mod.get("id_2p", 2))
    for c in circuits:
        if c.triphase:
            add("Disjoncteur 3P+N courbe C", f"{c.calibre} A", 1, mod.get("disj_3p_n", 4))
        else:
            add("Disjoncteur divisionnaire 1P+N courbe C", f"{c.calibre} A", 1, mod.get("disj_1p_n", 1))
    if any(c.appareil == "chauffe_eau" for c in circuits):
        add("Contacteur jour/nuit (heures creuses)", "20 A", 1, mod.get("contacteur", 2))
    if parafoudre:
        add("Parafoudre" + (" tétrapolaire" if alimentation == "tri" else "") + " + disjoncteur de déconnexion",
            "selon fabricant", 1, mod.get("parafoudre", 2) * (2 if alimentation == "tri" else 1))

    materiel = []
    modules = 0
    for (des, ref, m), nb in sorted(lignes.items()):
        materiel.append({"Désignation": des, "Calibre / réf.": ref, "Quantité": str(nb), "Modules (18 mm)": m * nb})
        modules += m * nb

    # Câbles : longueur cumulée par section (3G en monophasé, 5G en triphasé), marge de chantier comprise ;
    # les circuits de l'extérieur (jardin, portail) en câble U1000 R2V dans une gaine enterrée
    marge = 1 + regles.get("marge_cables_pct", 10) / 100
    couronne = regles.get("couronne_fils_m", 100)
    cables: dict[tuple, float] = {}
    for c in circuits:
        dehors = "extérieur" in (c.piece or "").lower()
        cle = (dehors, c.section, c.triphase)
        cables[cle] = cables.get(cle, 0) + c.longueur_m
    for (dehors, s, tri), l in sorted(cables.items()):
        l = math.ceil(round(l * marge, 6))
        if dehors:
            des = f"Câble U1000 R2V {'5G' if tri else '3G'}{s:g} mm² (enterré, extérieur)"
            ref = "en gaine TPC rouge, grillage avertisseur rouge"
        else:
            des = (f"Câble 5G{s:g} mm² (3 phases + neutre + terre)" if tri
                   else f"Câble / fils {s:g} mm² (phase + neutre + terre)")
            if tri:
                ref = ""
            elif l >= couronne * 0.8:
                n = math.ceil(l / couronne)
                ref = f"{n} couronne(s) de {couronne} m de chaque couleur (bleu, rouge, vert-jaune)"
            else:
                ref = f"au mètre : {l} m de chaque couleur (bleu, rouge, vert-jaune)"
        materiel.append({"Désignation": des, "Calibre / réf.": ref, "Quantité": f"≈ {l} m",
                         "Modules (18 mm)": 0})
    if circuits and not tete:
        materiel.append({"Désignation": "Mise à la terre (piquet ou boucle à fond de fouille, câble de terre, barrette de mesure)",
                         "Calibre / réf.": "", "Quantité": "1", "Modules (18 mm)": 0})

    reserve = regles["reserve_pct"] / 100
    rangees = math.ceil(modules * (1 + reserve) / regles["modules_par_rangee"]) if modules else 0
    return materiel, modules, rangees


# ---------------------------------------------------------------- point d'entrée

def calculer(besoins: list[Besoin], abonnement_kva: int = 9, tout_type_a: bool = False,
             parafoudre: bool = False, regles: dict | None = None, alimentation: str = "mono",
             departs: list[Depart] | None = None, nom_tableau: str = "Principal", divisionnaire: bool = False,
             chauffe_eau_hc: bool = False) -> Resultat:
    """``chauffe_eau_hc`` : le chauffe-eau chauffe la nuit (contacteur heures creuses) et ne compte pas dans la pointe."""
    regles = regles or charger_regles()
    alimentation = "tri" if alimentation == "tri" else "mono"
    alertes: list[str] = []
    circuits = besoins_vers_circuits(besoins, regles, alertes, alimentation)
    if departs:
        circuits += circuits_departs(departs, regles, alertes, len(circuits))
    ids = repartir(circuits, regles, tout_type_a, alertes) if circuits else []
    if divisionnaire:          # pas d'exigence « 2 circuits d'éclairage » pour un garage ou un atelier
        alertes[:] = [a for a in alertes if not a.startswith("Moins de 2 circuits d'éclairage")]
    charges = equilibrer_phases(ids, regles, alertes) if (alimentation == "tri" and ids) else {}
    # règle « amont » : chaque interrupteur différentiel au moins égal au disjoncteur de branchement (Consuel tranquille)
    amont = 0 if divisionnaire else calibre_branchement(abonnement_kva, regles, alimentation)
    if amont:
        possibles = sorted(int(c) for c in regles.get("calibres_id", [25, 40, 63]))
        mini = next((c for c in possibles if c >= amont), possibles[-1])
        for d in ids:
            if d.calibre < mini:
                d.calibre = mini
    materiel, modules, rangees = materiel_et_modules(ids, circuits, regles, parafoudre and not divisionnaire,
                                                     alimentation, tete=divisionnaire)
    if rangees > 4:
        par = regles["modules_par_rangee"]
        alertes.append(f"{rangees} rangées de {par} modules (réserve de 20 % comprise) : les coffrets s'arrêtent à 4 rangées. "
                       + ("Choisir un coffret de 18 modules par rangée (barre de gauche), ou deux coffrets côte à côte."
                          if par < 18 else "Prévoir deux coffrets côte à côte, ou un tableau divisionnaire."))
    cal_branchement = calibre_branchement(abonnement_kva, regles, alimentation)
    # Puissance foisonnée (tous les appareils ne tournent pas en même temps)
    foisonne_w = puissance_pointe(circuits, regles, chauffe_eau_hc)
    delestables = appareils_delestables(circuits, regles, chauffe_eau_hc)
    if cal_branchement and foisonne_w > abonnement_kva * 1000 * 1.3:
        conseil = (f" Un délesteur peut couper en priorité : {', '.join(delestables)}." if delestables else "")
        alertes.append(f"Puissance estimée en usage simultané ({foisonne_w / 1000:.1f} kW) nettement supérieure à "
                       f"l'abonnement ({abonnement_kva} kVA) : risque de coupures, envisager un délestage ou un abonnement supérieur."
                       + conseil)
    if alimentation == "tri" and not divisionnaire and abonnement_kva:
        # un appareil monophasé ne prend qu'une phase : au-delà du tiers de l'abonnement, il fait disjoncter
        par_phase = abonnement_kva * 1000 / 3
        for c in circuits:
            if not c.triphase and c.puissance_w > par_phase * 0.9:
                conseil = (" Le brancher en triphasé (« Plaque de cuisson triphasée », câble 5G2,5) : la plupart des plaques "
                           "le permettent par leur bornier." if c.appareil == "plaque" else
                           " Prendre un modèle triphasé, ou un abonnement plus fort.")
                alertes.append(f"{c.libelle} : {c.puissance_w / 1000:.1f} kW sur une seule phase, alors qu'en {abonnement_kva} kVA "
                               f"triphasé chaque phase ne fournit que {par_phase / 1000:.0f} kVA.{conseil}")
    if not parafoudre and not divisionnaire and any(c.appareil == "onduleur_pv" for c in circuits):
        alertes.append("Photovoltaïque : un parafoudre est conseillé (souvent demandé avec des panneaux solaires) : "
                       "coche « Parafoudre » et vois avec l'installateur.")
    if amont:
        alertes.append(f"Interrupteurs différentiels d'au moins {mini} A : au moins le calibre du disjoncteur de branchement "
                       f"({amont} A), règle « amont » de la NF C 15-100.")
    else:
        alertes.append("Calibres des différentiels estimés à partir des charges : à valider selon la puissance d'abonnement et les notices.")
    # Courant d'emploi du tableau (sert au calcul de son départ s'il est divisionnaire)
    if alimentation == "tri" and charges:
        ib = max(charges.values())
    else:
        ib = sum(c.intensite_estimee for c in circuits)
    ib = round(ib * regles.get("foisonnement_divisionnaire", 0.8), 1)
    if circuits:
        ib = max(ib, max(c.calibre for c in circuits) * 0.8)
    return Resultat(differentiels=ids, circuits=circuits, materiel=materiel, modules=modules,
                    rangees=rangees, alertes=alertes, abonnement_kva=abonnement_kva,
                    calibre_branchement=0 if divisionnaire else cal_branchement, parafoudre=parafoudre and not divisionnaire,
                    alimentation=alimentation, charges_phases=charges, nom_tableau=nom_tableau, intensite_emploi=ib,
                    puissance_pointe_w=round(foisonne_w), delestables=delestables)


# Appareils qu'un délesteur peut couper quelques minutes sans gêne (ordre de priorité)
DELESTABLES = ["chauffe_eau", "irve_borne", "irve_borne_tri", "irve_prise", "pac", "pac_tri", "chauffage", "seche_linge"]


CHAUFFAGE_CLIM = {"pac", "pac_tri", "chauffage"}
MOTS_CLIM = ("clim", "froid", "rafra")


def saison(c: Circuit) -> str | None:
    """« ete » pour une climatisation, « hiver » pour un chauffage (PAC, radiateurs), sinon None."""
    if c.appareil not in CHAUFFAGE_CLIM:
        return None
    # le nom de l'appareil (« Pompe à chaleur / climatisation ») ne dit rien : c'est le nom du circuit qui compte
    texte = c.nom_circuit.lower()
    return "ete" if c.appareil != "chauffage" and any(m in texte for m in MOTS_CLIM) else "hiver"


def puissance_pointe(circuits: list[Circuit], regles: dict, chauffe_eau_hc: bool = False) -> float:
    """Puissance foisonnée des gros appareils, telle qu'elle peut vraiment arriver en même temps.

    Le chauffe-eau en heures creuses ne compte pas (il chauffe la nuit) ; le chauffage et la climatisation ne tournent
    jamais ensemble (hiver ou été) : seule la plus forte des deux saisons compte."""
    f = lambda c: c.puissance_w * regles["appareils"][c.appareil].get("facteur", 1.0)
    autres = sum(f(c) for c in circuits if saison(c) is None and not (chauffe_eau_hc and c.appareil == "chauffe_eau"))
    hiver = sum(f(c) for c in circuits if saison(c) == "hiver")
    ete = sum(f(c) for c in circuits if saison(c) == "ete")
    return autres + max(hiver, ete)


def appareils_delestables(circuits: list[Circuit], regles: dict, chauffe_eau_hc: bool = False) -> list[str]:
    presents = {c.appareil for c in circuits}
    noms = [regles["appareils"][a].get("court", regles["appareils"][a]["nom"]) for a in DELESTABLES
            if a in presents and not (chauffe_eau_hc and a == "chauffe_eau")]
    return [n if n.isupper() else n.lower() for n in noms]            # « PAC » reste en capitales


def calculer_installation(besoins: list[Besoin], divisionnaires: list[dict], abonnement_kva: int = 9,
                          tout_type_a: bool = False, parafoudre: bool = False, regles: dict | None = None,
                          alimentation: str = "mono", chauffe_eau_hc: bool = False) -> dict[str, Resultat]:
    """Tableau principal + tableaux divisionnaires ; chaque divisionnaire ajoute un départ au principal.

    ``divisionnaires`` : [{"nom": "Garage", "distance": 25}, …]. Les besoins dont le tableau n'existe pas
    vont au tableau principal."""
    regles = regles or charger_regles()
    noms = [str(d.get("nom") or "").strip() for d in divisionnaires]
    noms = [n for n in dict.fromkeys(noms) if n and n != "Principal"]
    resultats: dict[str, Resultat] = {}
    departs: list[Depart] = []
    for d in divisionnaires:
        nom = str(d.get("nom") or "").strip()
        if nom not in noms or nom in resultats:
            continue
        siens = [b for b in besoins if b.tableau == nom]
        r = calculer(siens, abonnement_kva, tout_type_a, False, regles, alimentation,
                     nom_tableau=nom, divisionnaire=True, chauffe_eau_hc=chauffe_eau_hc)
        resultats[nom] = r
        if r.circuits:
            departs.append(Depart(nom, r.intensite_emploi, float(d.get("distance") or 20), alimentation == "tri"))
        else:
            r.alertes.insert(0, "Aucun appareil rattaché à ce tableau : choisis-le dans la colonne « Tableau ».")
    principaux = [b for b in besoins if b.tableau not in resultats]
    principal = calculer(principaux, abonnement_kva, tout_type_a, parafoudre, regles, alimentation, departs=departs,
                         chauffe_eau_hc=chauffe_eau_hc)
    if alimentation == "tri":
        accorder_phases(principal, resultats, regles)
    return {"Principal": principal, **resultats}


def accorder_phases(principal: Resultat, divisionnaires: dict[str, Resultat], regles: dict) -> None:
    """Triphasé : chaque divisionnaire équilibre ses phases seul, et le principal comptait son départ comme une charge
    égale sur les trois phases. Ici, les phases du divisionnaire sont renommées pour que sa phase la plus chargée
    (poste à souder, compresseur…) tombe sur la phase la moins chargée de la maison. Le câble de départ reste
    raccordé L1 → L1, L2 → L2, L3 → L3 : seuls les noms de phase des circuits du divisionnaire changent."""
    if not principal.charges_phases:
        return
    base = dict(principal.charges_phases)
    departs = {c.piece: c for c in principal.circuits if c.appareil == "divisionnaire" and c.phase == "Tri"}
    for nom, r in divisionnaires.items():
        dep = departs.get(nom)
        if dep is None or not r.charges_phases or not any(r.charges_phases.values()):
            continue
        for p in PHASES:
            base[p] -= dep.intensite_estimee                 # retire la charge égale comptée sur chaque phase
        haut = max(r.charges_phases.values())
        echelle = dep.intensite_estimee / haut if haut else 0.0
        meilleure = min(itertools.permutations(PHASES),
                        key=lambda perm: (max(base[perm[i]] + r.charges_phases[p] * echelle
                                              for i, p in enumerate(PHASES)), perm))
        vers = dict(zip(PHASES, meilleure))
        for p in PHASES:
            base[vers[p]] += r.charges_phases[p] * echelle
        if any(k != v for k, v in vers.items()):
            for d in r.differentiels:
                d.phase = vers.get(d.phase, d.phase)
            for c in r.circuits:
                c.phase = vers.get(c.phase, c.phase)
            r.charges_phases = {vers[p]: v for p, v in r.charges_phases.items()}
            r.charges_phases = {p: r.charges_phases[p] for p in PHASES}
        plus = max(r.charges_phases, key=r.charges_phases.get)
        dep.notes.append(f"Phases accordées avec la maison : la phase la plus chargée de « {nom} » ({plus}) est "
                         f"une phase peu chargée du tableau principal. Raccorder le câble de départ L1 → L1, "
                         f"L2 → L2, L3 → L3.")
    principal.charges_phases = {p: round(max(v, 0.0), 1) for p, v in base.items()}
    principal.alertes[:] = [a for a in principal.alertes if not a.startswith("Phases déséquilibrées")]
    ch = principal.charges_phases
    haut, bas = max(ch.values()), min(ch.values())
    if haut and (haut - bas) / haut * 100 > regles.get("desequilibre_max_pct", 30):
        principal.alertes.append(f"Phases déséquilibrées (L1 {ch['L1']} A, L2 {ch['L2']} A, L3 {ch['L3']} A) : "
                                 f"déplacer des circuits d'un différentiel à l'autre pour mieux répartir.")


def besoin_depuis_dict(d: dict) -> Besoin:
    champs = {k: d[k] for k in Besoin.__dataclass_fields__ if k in d and d[k] is not None}
    return Besoin(**champs)


def besoin_vers_dict(b: Besoin) -> dict:
    return asdict(b)
