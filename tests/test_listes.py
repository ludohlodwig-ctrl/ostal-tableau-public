import pandas as pd

from tableau.listes import repartir_par_tableau


def test_une_liste_par_tableau_triee_par_piece():
    df = pd.DataFrame([
        {"Tableau": "Principal", "Pièce": "Séjour", "Appareil": "Éclairage"},
        {"Tableau": "Annexe", "Pièce": "Salle de sport", "Appareil": "Éclairage"},
        {"Tableau": "Principal", "Pièce": "Buanderie", "Appareil": "Lave-linge"},
        {"Tableau": "Annexe", "Pièce": "Atelier", "Appareil": "Prises"},
        {"Tableau": "Ancien", "Pièce": "Cave", "Appareil": "Éclairage"},
        {"Tableau": None, "Pièce": "Bureau", "Appareil": "Prises"},
    ])
    parts = repartir_par_tableau(df, ["Principal", "Annexe"])
    assert list(parts["Principal"]["Pièce"]) == ["Buanderie", "Bureau", "Cave", "Séjour"]
    assert set(parts["Principal"]["Tableau"]) == {"Principal"}
    assert list(parts["Annexe"]["Pièce"]) == ["Atelier", "Salle de sport"]
    assert sum(len(p) for p in parts.values()) == len(df)


def test_tri_par_circuit_et_resume():
    from tableau.listes import libelle_tableau, resume_tableau
    df = pd.DataFrame([
        {"Tableau": "Principal", "Pièce": "Séjour", "Appareil": "Éclairage", "Circuit": "Éclairage nord"},
        {"Tableau": "Principal", "Pièce": "Cuisine", "Appareil": "Four", "Circuit": None},
        {"Tableau": "Principal", "Pièce": "Bureau", "Appareil": "Prises", "Circuit": "Prises bureau"},
        {"Tableau": "Principal", "Pièce": "Hall", "Appareil": "Éclairage", "Circuit": "Éclairage nord"},
    ])
    part = repartir_par_tableau(df, ["Principal"], "circuit")["Principal"]
    assert list(part["Pièce"]) == ["Hall", "Séjour", "Bureau", "Cuisine"]       # même circuit groupé, sans nom à la fin
    assert resume_tableau(part) == "4 pièce(s) : Bureau, Cuisine, Hall, Séjour · 3 circuits"
    assert libelle_tableau("Principal") == "Maison (tableau principal)" and libelle_tableau("Annexe", True) == "Annexe"
