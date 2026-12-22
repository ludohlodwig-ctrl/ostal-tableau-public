from tableau.consuel import avancement, preparer
from tableau.controle import PieceDeclaree, controler
from tableau.moteur import Besoin, calculer_installation, charger_regles

R = charger_regles()


def test_points_automatiques():
    inst = calculer_installation([Besoin("eclairage", "Séjour", 4), Besoin("eclairage", "Chambre", 2),
                                  Besoin("prises_16", "Séjour", 5), Besoin("prises_16", "Chambre", 3),
                                  Besoin("plaque", "Cuisine"), Besoin("four", "Cuisine"), Besoin("lave_linge"),
                                  Besoin("lave_vaisselle"), Besoin("prises_20", "Atelier", 4, tableau="Garage")],
                                 [{"nom": "Garage", "distance": 20}], regles=R)
    rc = controler([PieceDeclaree("Séjour", "Séjour", 18), PieceDeclaree("Chambre", "Chambre", 10)], list(inst.values()), R)
    pts = {p.id: p for p in preparer(inst, rc, None, 45)}
    for ident in ("id_30", "id_nombre", "id_8", "id_type", "calibres", "chute", "eclairage_2", "pieces", "specialises"):
        assert pts[ident].auto is True, (ident, pts[ident].detail)
    assert pts["terre_valeur"].auto is True
    assert pts["sdb_volumes"].auto is None
    faits, total = avancement(list(pts.values()), {"sdb_volumes": True})
    assert faits == sum(1 for p in pts.values() if p.auto) + 1


def test_terre_trop_haute_et_absente():
    inst = calculer_installation([Besoin("eclairage", quantite=2), Besoin("eclairage", quantite=2)], [], regles=R)
    assert next(p for p in preparer(inst, None, None, 250) if p.id == "terre_valeur").auto is False
    assert next(p for p in preparer(inst, None, None, 0) if p.id == "terre_valeur").auto is False
