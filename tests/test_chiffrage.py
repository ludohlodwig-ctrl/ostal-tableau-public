from tableau.chiffrage import charger_prix, chiffrer, csv_budget, csv_courses, enregistrer_prix, totaux
from tableau.moteur import Besoin, calculer, calculer_installation, charger_regles
from tableau.reseau import OptionsReseau, PieceReseau, calculer_reseau

R = charger_regles()


def projet():
    besoins = [Besoin("eclairage", "Séjour", 5), Besoin("eclairage", "Chambre", 3), Besoin("prises_16", "Séjour", 7),
               Besoin("plaque", "Cuisine"), Besoin("lave_linge"), Besoin("chauffe_eau"),
               Besoin("prises_20", "Garage", 4, tableau="Garage")]
    return calculer_installation(besoins, [{"nom": "Garage", "distance": 20}], parafoudre=True, regles=R)


def test_tout_le_materiel_a_un_prix():
    res = projet()
    rr = calculer_reseau([PieceReseau("Séjour", "Séjour", 2, 1), PieceReseau("Jardin", "Extérieur", 0, 0, 2)],
                         OptionsReseau(grade="3TV"))
    lignes = chiffrer(list(res.values()), rr, R["appareils"], charger_prix())
    inconnus = [l.designation for l in lignes if not l.connu]
    assert inconnus == [], inconnus
    t = totaux(lignes)
    assert t["Total"] > 300 and {"Tableau", "Câbles", "Appareillage", "Réseau"} <= set(t)
    par = {l.designation: l for l in lignes}
    assert par["Prise de courant 16 A 2P+T + boîte"].quantite == 7 + 4
    assert par["Point lumineux (DCL + interrupteur + boîtes)"].quantite == 8
    ac = [l for l in lignes if "type AC" in l.designation]
    assert all(l.prix_unitaire in (35, 60) for l in ac)           # « type a » ne doit pas capter « type ac »
    assert csv_courses(lignes).startswith("﻿".encode()) and b"TOTAL" in csv_courses(lignes)
    assert b"Logement" in csv_budget("Maison", lignes)


def test_prix_personnels(tmp_path):
    perso = tmp_path / "prix.json"
    regles = charger_prix()
    next(r for r in regles if r["id"] == "disj")["prix"] = 7
    enregistrer_prix(perso, regles)
    assert next(r for r in charger_prix(perso) if r["id"] == "disj")["prix"] == 7
    assert next(r for r in charger_prix() if r["id"] == "disj")["prix"] == 9.5


def test_postes_sur_devis_ajoutes_au_total():
    from tableau.chiffrage import lignes_devis
    res = projet()
    sans = totaux(chiffrer(list(res.values()), None, R["appareils"], charger_prix()))["Total"]
    devis = [{"Poste": "Pompe à chaleur air/eau + plancher chauffant", "Montant (€)": 12000},
             {"Poste": "Clim gainable zonée (combles)", "Montant (€)": None}, {"Poste": "", "Montant (€)": 5}]
    lignes = chiffrer(list(res.values()), None, R["appareils"], charger_prix(), devis)
    t = totaux(lignes)
    assert t["Devis"] == 12000 and t["Total"] == round(sans + 12000, 2)
    a_saisir = [l.designation for l in lignes if not l.connu]
    assert a_saisir == ["Clim gainable zonée (combles)"]
    assert len(lignes_devis(devis)) == 2


def test_boites_de_derivation():
    from tableau.chiffrage import BOITE_DERIVATION, BORNE, bornes_pour
    assert [bornes_pour(n) for n in (1, 4, 5, 7, 8)] == [3, 3, 6, 6, 9]    # 1 borne par fil jusqu'à 4 points
    besoins = [Besoin("eclairage", "Séjour", 6, circuit="Éclairage séjour"),
               Besoin("prises_16", "Atelier", 5, longueur_m=60, circuit="Prises atelier"),
               Besoin("prises_16", "Hall", 3, longueur_m=60, circuit="Prises hall")]
    res = list(calculer_installation(besoins, [], regles=R).values())
    gros = [c for r in res for c in r.circuits if c.section >= 4]
    assert {c.nom_circuit for c in gros} == {"Prises atelier", "Prises hall"}
    sans = {l.designation: l.quantite for l in chiffrer(res, None, R["appareils"], charger_prix())}
    assert sans[BOITE_DERIVATION] == 2 and sans[BORNE] == 6 + 3          # une boîte par circuit de prises en 4 mm²
    boites = [{"Circuit": "éclairage séjour", "Points": 6}, {"Circuit": "Prises hall", "Points": 3},
              {"Circuit": "", "Points": 2}, {"Circuit": "nan", "Points": 1}]
    lignes = chiffrer(res, None, R["appareils"], charger_prix(), None, boites)
    par = {l.designation: l for l in lignes}
    assert par[BOITE_DERIVATION].quantite == 3                         # 2 araignées + l'atelier, pas de doublon pour le hall
    assert par[BORNE].quantite == 6 + 3 + 6
    assert par[BOITE_DERIVATION].connu and par[BORNE].connu and par[BOITE_DERIVATION].categorie == "Appareillage"
