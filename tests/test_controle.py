from tableau.controle import PieceDeclaree, controler
from tableau.moteur import Besoin, calculer, charger_regles

R = charger_regles()


def test_controle_pieces():
    res = calculer([Besoin("eclairage", "Séjour", 2), Besoin("prises_16", "Séjour", 7),
                    Besoin("prises_16", "Chambre 1", 2), Besoin("eclairage", "Chambre 1", 1),
                    Besoin("prises_cuisine", "Cuisine", 6), Besoin("eclairage", "Cuisine", 1),
                    Besoin("four", "Cuisine"), Besoin("lave_linge", "Buanderie"), Besoin("lave_vaisselle", "Cuisine"),
                    Besoin("plaque", "Cuisine"), Besoin("eclairage", "Grenier", 1)], regles=R)
    pieces = [PieceDeclaree("Séjour", "Séjour", 35), PieceDeclaree("chambre 1", "Chambre", 12),
              PieceDeclaree("Cuisine", "Cuisine", 10), PieceDeclaree("WC", "WC", 2)]
    rc = controler(pieces, [res], R)
    par_nom = {l.piece: l for l in rc.lignes}
    assert par_nom["Séjour"].prises_min == 9 and not par_nom["Séjour"].ok      # 35 m² : 5 + 4 tranches de 4 m²
    assert not par_nom["chambre 1"].ok and par_nom["chambre 1"].prises == 2   # 3 demandées
    assert par_nom["Cuisine"].ok
    assert not par_nom["WC"].ok and par_nom["WC"].points == 0                 # aucun point lumineux
    assert rc.logement == []                                                  # 3 spécialisés + cuisson
    assert set(rc.non_declarees) == {"Buanderie", "Grenier"}


def test_logement_sans_cuisson():
    res = calculer([Besoin("eclairage", "Séjour", 2), Besoin("eclairage", "Séjour", 2)], regles=R)
    rc = controler([], [res], R)
    assert len(rc.logement) == 2


def test_sejour_par_tranches():
    from tableau.controle import _minimums
    regle = R["minimums_pieces"]["Séjour"]
    assert [_minimums(regle, s)[0] for s in (18, 20, 21, 24, 28, 30)] == [5, 5, 6, 6, 7, 8]
