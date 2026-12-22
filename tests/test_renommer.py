import pandas as pd

from tableau.renommer import renommer_projet


def test_renommer_partout():
    etat = {
        "besoins": pd.DataFrame([{"Pièce": "Chambre 1", "Appareil": "Éclairage"}, {"Pièce": "chambre  1", "Appareil": "Prises"},
                                 {"Pièce": "Séjour", "Appareil": "Éclairage"}]),
        "reseau": pd.DataFrame([{"Pièce": "Chambre 1", "RJ45": 1}]),
        "pieces": pd.DataFrame([{"Pièce": "Chambre 1", "Type": "Chambre", "Surface (m²)": 12}]),
        "diag_circuits": pd.DataFrame([{"Repère": "3", "Pièce": "Chambre 1"}]),
        "positions": {"chambre 1|prise|C4||0": [10, 20], "séjour|lumiere|C1||0": [5, 5]},
    }
    nouvel, compte = renommer_projet(etat, "Chambre 1", "Chambre  Jordan")
    assert compte == {"besoins": 2, "reseau": 1, "pieces": 1, "diag_circuits": 1}
    assert list(nouvel["besoins"]["Pièce"]) == ["Chambre Jordan", "Chambre Jordan", "Séjour"]
    assert nouvel["pieces"].iloc[0]["Surface (m²)"] == 12
    assert "chambre jordan|prise|C4||0" in nouvel["positions"] and "séjour|lumiere|C1||0" in nouvel["positions"]
    assert list(etat["besoins"]["Pièce"])[0] == "Chambre 1"          # l'état d'origine n'est pas modifié


def test_fusion_de_deux_pieces():
    etat = {"pieces": pd.DataFrame([{"Pièce": "Bureau", "Type": "Bureau"}, {"Pièce": "Chambre 4", "Type": "Chambre"}])}
    nouvel, _ = renommer_projet(etat, "Chambre 4", "bureau")
    assert len(nouvel["pieces"]) == 1 and nouvel["pieces"].iloc[0]["Type"] == "Bureau"
