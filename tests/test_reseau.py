import xml.etree.ElementTree as ET

from tableau.reseau import OptionsReseau, PieceReseau, calculer_reseau, charger_regles_reseau, generer_svg_reseau

R = charger_regles_reseau()


def maison():
    return [PieceReseau("Séjour", "Séjour", rj45=2, tv=1, longueur_m=10),
            PieceReseau("Chambre 1", "Chambre", rj45=1, longueur_m=15),
            PieceReseau("Chambre 2", "Chambre", rj45=1, longueur_m=18),
            PieceReseau("Jardin", "Extérieur", rj45=0, poe=2, longueur_m=25)]


def test_maison_conforme_sans_alerte():
    res = calculer_reseau(maison(), OptionsReseau(), R)
    assert res.alertes == []
    assert res.ports_total == 7
    assert res.ports_switch == 4 + 2 + 1 - 0  # 4 RJ45 + 2 PoE + box
    assert res.taille_switch == 8
    assert res.sorties_tv == 4


def test_sejour_une_seule_prise():
    pieces = [PieceReseau("Séjour", "Séjour", rj45=1), PieceReseau("Chambre", "Chambre", rj45=1)]
    res = calculer_reseau(pieces, OptionsReseau(), R)
    assert any("Séjour" in a for a in res.alertes)


def test_trois_pieces_il_faut_deux_autres_pieces_equipees():
    pieces = [PieceReseau("Séjour", "Séjour", rj45=2), PieceReseau("Ch1", "Chambre", rj45=1),
              PieceReseau("Ch2", "Chambre", rj45=0)]
    res = calculer_reseau(pieces, OptionsReseau(), R)
    assert any("2 autre(s) pièce(s)" in a for a in res.alertes)


def test_minimum_4_connecteurs_coffret():
    res = calculer_reseau([PieceReseau("Séjour", "Séjour", rj45=2)], OptionsReseau(), R)
    assert res.ports_total == 4


def test_longueur_trop_grande():
    pieces = maison() + [PieceReseau("Atelier", "Garage / atelier", rj45=1, longueur_m=120)]
    res = calculer_reseau(pieces, OptionsReseau(), R)
    assert any("90 m" in a for a in res.alertes)


def test_parafoudre_telephonique():
    res = calculer_reseau(maison(), OptionsReseau(cuivre=True, parafoudre_electrique=True), R)
    assert any("Parafoudre téléphonique" in c for c in res.coffret)


def test_tv_hors_rj45():
    res = calculer_reseau(maison(), OptionsReseau(tv_par_rj45=False), R)
    assert res.sorties_tv == 0 and any("coaxial" in a for a in res.alertes)


def test_poe_et_grade_3tv():
    res = calculer_reseau(maison(), OptionsReseau(grade="3TV"), R)
    assert any("PoE" in c for c in res.coffret)
    assert any("6A" in m["Désignation"] for m in res.materiel)


def test_svg_valide():
    res = calculer_reseau(maison() + [PieceReseau("Salon & <TV>", "Autre", rj45=1, longueur_m=95)], OptionsReseau(), R)
    ET.fromstring(generer_svg_reseau(res, "Test & co"))
    ET.fromstring(generer_svg_reseau(calculer_reseau([], OptionsReseau(), R)))


def test_gaine_verte_pour_le_reseau_du_jardin():
    res = calculer_reseau(maison(), OptionsReseau())
    gaine = next(m for m in res.materiel if m["Désignation"].startswith("Gaine TPC verte"))
    assert gaine["Quantité"] == "≈ 55 m"                     # 2 câbles × 25 m + 10 %


def _atelier(**kw):
    pieces = [PieceReseau("Séjour", "Séjour", 2, 0, 0, 12), PieceReseau("Chambre Jordan", "Chambre", 1, 0, 0, 15),
              PieceReseau("Bureau", "Bureau", 1, 0, 0, 10),
              PieceReseau("Atelier mécanique", "Garage / atelier", 2, 0, 1, 30, batiment_separe=True),
              PieceReseau("Salle de sport", "Autre", 1, 0, 0, 38, batiment_separe=True)]
    return calculer_reseau(pieces, OptionsReseau(**kw))


def test_batiment_separe_fibre_une_liaison_et_un_switch_local():
    res = _atelier()
    assert res.liaison["type"] == "fibre" and res.liaison["longueur_m"] == 30       # la plus courte pièce du bâtiment
    assert res.liaison["pieces"] == ["Atelier mécanique", "Salle de sport"]
    assert res.liaison["switch_ports"] == 5                                        # 3 RJ45 + 1 PoE + la liaison
    assert res.ports_switch == 4 + 1 + 1                                           # maison + box + liaison
    noms = " | ".join(m["Désignation"] for m in res.materiel)
    assert "fibre optique pour l'extérieur" in noms and "Convertisseur fibre" in noms
    assert "Gaine TPC verte" in noms and "(bâtiment séparé)" in noms
    assert any("Départ vers le bâtiment séparé" in c for c in res.coffret)
    assert any("jamais dans la gaine rouge" in c for c in res.conseils)
    prises = next(m for m in res.materiel if m["Remarque"] == "prises murales")
    assert prises["Quantité"] == "7"                                               # 4 maison + 3 atelier


def test_batiment_separe_cuivre_parafoudres_et_bandeau():
    res = _atelier(liaison_batiment="cuivre", longueur_liaison_m=95)
    assert any("95 m > 90 m" in a for a in res.alertes)
    assert any("parafoudre RJ45" in c for c in res.conseils)
    para = next(m for m in res.materiel if m["Désignation"] == "Parafoudre RJ45 Ethernet")
    assert para["Quantité"] == "2"
    assert res.ports_total == 5                                                    # 4 prises maison + la liaison sur le bandeau
    from tableau.vue_face import _ports
    assert ("liaison", "Bâtiment séparé") in _ports(res.pieces, res.liaison)
    assert not any(n == "Atelier mécanique" for _, n in _ports(res.pieces, res.liaison))


def test_batiment_separe_wifi_sans_gaine_et_tv_signalee():
    pieces = [PieceReseau("Séjour", "Séjour", 2, 0, 0, 12), PieceReseau("Garage", "Garage / atelier", 1, 1, 0, 20, batiment_separe=True)]
    res = calculer_reseau(pieces, OptionsReseau(liaison_batiment="wifi"))
    noms = " | ".join(m["Désignation"] for m in res.materiel)
    assert "Pont Wi-Fi" in noms and "Gaine TPC verte" not in noms
    assert any("TV dans le bâtiment séparé" in a for a in res.alertes)


def test_sans_batiment_separe_rien_ne_change():
    pieces = [PieceReseau("Séjour", "Séjour", 2, 0, 0, 12), PieceReseau("Chambre", "Chambre", 1, 0, 0, 15),
              PieceReseau("Bureau", "Bureau", 1, 0, 0, 10)]
    res = calculer_reseau(pieces, OptionsReseau())
    assert res.liaison is None and res.ports_switch == 5
    assert not any("bâtiment séparé" in m["Désignation"] for m in res.materiel)
