from tableau.moteur import Besoin, calculer, charger_regles, chute_tension_pct
from tableau.schema import generer_svg

R = charger_regles()


def test_prises_decoupees_au_dela_de_8():
    res = calculer([Besoin("prises_16", "Séjour", quantite=11), Besoin("eclairage", quantite=3),
                    Besoin("eclairage", quantite=3)], regles=R)
    prises = [c for c in res.circuits if c.appareil == "prises_16"]
    assert len(prises) == 2
    assert all(c.calibre == 16 and c.section == 1.5 for c in prises)


def test_plaque_et_lave_linge_sur_type_a():
    res = calculer([Besoin("plaque", longueur_m=5), Besoin("lave_linge", longueur_m=5),
                    Besoin("eclairage", quantite=4), Besoin("eclairage", quantite=4)], regles=R)
    for d in res.differentiels:
        for c in d.circuits:
            if c.appareil in ("plaque", "lave_linge"):
                assert d.type in ("A", "F", "B")
    plaque = next(c for c in res.circuits if c.appareil == "plaque")
    assert plaque.calibre == 32 and plaque.section == 6


def test_au_moins_deux_differentiels_et_8_circuits_max():
    besoins = [Besoin("prises_16", quantite=4) for _ in range(14)] + [Besoin("eclairage", quantite=3) for _ in range(3)]
    res = calculer(besoins, regles=R)
    assert len(res.differentiels) >= 2
    assert all(len(d.circuits) <= R["max_circuits_par_id"] for d in res.differentiels)
    assert sum(len(d.circuits) for d in res.differentiels) == len(res.circuits)


def test_eclairages_sur_differentiels_differents():
    res = calculer([Besoin("eclairage", quantite=4), Besoin("eclairage", quantite=4)], regles=R)
    porteurs = [d.repere for d in res.differentiels for c in d.circuits if c.appareil == "eclairage"]
    assert len(set(porteurs)) == 2


def test_chauffage_par_puissance():
    res = calculer([Besoin("chauffage", puissance_w=4000, longueur_m=5)], regles=R)
    c = res.circuits[0]
    assert (c.calibre, c.section) == (20, 2.5)


def test_appareil_puissant_calibre_augmente():
    res = calculer([Besoin("four", puissance_w=5000, longueur_m=5)], regles=R)
    assert res.circuits[0].calibre == 25


def test_longueur_augmente_section():
    res = calculer([Besoin("lave_linge", puissance_w=2200, longueur_m=80)], regles=R)
    assert res.circuits[0].section > 2.5


def test_borne_ve_differentiel_dedie():
    res = calculer([Besoin("irve_borne", longueur_m=10)], regles=R)
    dedies = [d for d in res.differentiels if d.dedie]
    assert len(dedies) == 1 and dedies[0].calibre >= 40


def test_tout_type_a():
    res = calculer([Besoin("eclairage", quantite=3), Besoin("eclairage", quantite=3)], tout_type_a=True, regles=R)
    assert all(d.type != "AC" for d in res.differentiels)


def test_chute_tension_formule():
    # 2 × 0,0225 × 20 m × 16 A / 1,5 mm² = 9,6 V → 4,17 %
    assert abs(chute_tension_pct(16, 20, 1.5, R) - 4.17) < 0.01


def test_svg_valide():
    import xml.etree.ElementTree as ET
    res = calculer([Besoin("eclairage", "Séjour & cuisine", quantite=3), Besoin("plaque")], parafoudre=True, regles=R)
    ET.fromstring(generer_svg(res, "Test <maison>"))
    ET.fromstring(generer_svg(calculer([], regles=R)))


# ---------------------------------------------------------------- triphasé

def test_appareil_tri_refuse_en_mono():
    res = calculer([Besoin("plaque_tri")], regles=R)
    assert not res.circuits and any("triphasé" in a for a in res.alertes)


def test_tri_equilibrage_et_tetrapolaire():
    besoins = ([Besoin("plaque_tri", longueur_m=8), Besoin("irve_borne_tri", longueur_m=12)]
               + [Besoin("prises_16", quantite=6) for _ in range(6)]
               + [Besoin("eclairage", quantite=4) for _ in range(3)]
               + [Besoin("lave_linge"), Besoin("four"), Besoin("chauffe_eau")])
    res = calculer(besoins, abonnement_kva=12, alimentation="tri", regles=R)
    tetra = [d for d in res.differentiels if d.tetrapolaire]
    assert len(tetra) == 2                                      # plaque tri + borne dédiée
    borne = next(d for d in tetra if d.dedie)
    assert borne.type == "B"
    mono = [d for d in res.differentiels if not d.tetrapolaire]
    assert all(d.phase in ("L1", "L2", "L3") for d in mono)
    assert len({d.phase for d in mono}) >= 2                    # réparti sur plusieurs phases
    assert set(res.charges_phases) == {"L1", "L2", "L3"}
    assert res.calibre_branchement == 18                        # 12 kVA / (√3 × 400) ≈ 17,3 A
    assert any("4P" in m["Désignation"] for m in res.materiel)
    assert any("5G" in m["Désignation"] for m in res.materiel)


def test_chute_tension_tri():
    # √3 × 0,0225 × 50 m × 16 A / 2,5 mm² = 12,47 V → 3,12 % de 400 V
    assert abs(chute_tension_pct(16, 50, 2.5, R, triphase=True) - 3.12) < 0.01


def test_svg_tri_valide():
    import xml.etree.ElementTree as ET
    res = calculer([Besoin("plaque_tri"), Besoin("eclairage", quantite=3), Besoin("eclairage", quantite=3)],
                   alimentation="tri", abonnement_kva=12, regles=R)
    ET.fromstring(generer_svg(res, "Tri"))


# ---------------------------------------------------------------- tableaux divisionnaires

def test_installation_avec_divisionnaire():
    from tableau.moteur import calculer_installation
    besoins = [Besoin("eclairage", quantite=4), Besoin("eclairage", quantite=4), Besoin("prises_16", quantite=6),
               Besoin("eclairage", "Garage", 3, tableau="Garage"), Besoin("prises_20", "Garage", 6, tableau="Garage"),
               Besoin("autre", "Atelier", puissance_w=2500, tableau="Garage")]
    res = calculer_installation(besoins, [{"nom": "Garage", "distance": 40}], regles=R)
    assert list(res) == ["Principal", "Garage"]
    garage = res["Garage"]
    assert len(garage.circuits) == 3 and any("sectionneur" in m["Désignation"] for m in garage.materiel)
    depart = [c for c in res["Principal"].circuits if c.appareil == "divisionnaire"]
    assert len(depart) == 1
    d = depart[0]
    assert d.calibre >= 20 and d.chute_tension_pct <= R["chute_max_depart_pct"]
    id_depart = next(i for i in res["Principal"].differentiels if d in i.circuits)
    assert id_depart.sensibilite == 300 and id_depart.selectif and id_depart.dedie
    assert any("300 mA" in m["Désignation"] for m in res["Principal"].materiel)


def test_divisionnaire_sans_appareil():
    from tableau.moteur import calculer_installation
    res = calculer_installation([Besoin("eclairage", quantite=3), Besoin("eclairage", quantite=3)],
                                [{"nom": "Abri", "distance": 15}], regles=R)
    assert not res["Abri"].circuits
    assert not any(c.appareil == "divisionnaire" for c in res["Principal"].circuits)


def test_depart_300ma_ne_compte_pas_dans_le_minimum():
    from tableau.moteur import calculer_installation
    res = calculer_installation([Besoin("eclairage", quantite=3), Besoin("eclairage", quantite=3),
                                 Besoin("prises_20", "Atelier", 6, tableau="Garage")], [{"nom": "Garage", "distance": 30}], regles=R)
    trente = [d for d in res["Principal"].differentiels if d.sensibilite == 30]
    assert len(trente) >= 2
    porteurs = {d.repere for d in trente for c in d.circuits if c.appareil == "eclairage"}
    assert len(porteurs) == 2


# ---------------------------------------------------------------- regroupement par circuit

def test_regroupement_prises_chambres():
    from tableau.controle import PieceDeclaree, controler
    besoins = [Besoin("prises_16", "Chambre 1", 3, circuit="Prises chambres"),
               Besoin("prises_16", "Chambre 2", 3, circuit="prises  chambres"),
               Besoin("prises_16", "Chambre 3", 2, circuit="Prises chambres"),
               Besoin("eclairage", "Chambre 1", 1, circuit="Lumières chambres"),
               Besoin("eclairage", "Chambre 2", 1, circuit="Lumières chambres"),
               Besoin("eclairage", "Chambre 3", 1, circuit="Lumières chambres"),
               Besoin("eclairage", "Séjour", 4)]
    res = calculer(besoins, regles=R)
    prises = [c for c in res.circuits if c.appareil == "prises_16"]
    assert len(prises) == 1 and prises[0].quantite == 8
    assert prises[0].par_piece() == [("Chambre 1", 3), ("Chambre 2", 3), ("Chambre 3", 2)]
    assert len([c for c in res.circuits if c.appareil == "eclairage"]) == 2
    rc = controler([PieceDeclaree("Chambre 1", "Chambre"), PieceDeclaree("Chambre 3", "Chambre")], [res], R)
    par = {l.piece: l for l in rc.lignes}
    assert par["Chambre 1"].prises == 3 and par["Chambre 1"].ok
    assert par["Chambre 3"].prises == 2 and not par["Chambre 3"].ok           # 3 prises demandées


def test_regroupement_trop_de_prises_garde_les_pieces_entieres():
    besoins = [Besoin("prises_16", f"Chambre {k}", 3, circuit="Chambres") for k in range(1, 5)]   # 12 prises
    res = calculer(besoins + [Besoin("eclairage", quantite=2), Besoin("eclairage", quantite=2)], regles=R)
    prises = [c for c in res.circuits if c.appareil == "prises_16"]
    assert len(prises) == 2 and sorted(c.quantite for c in prises) == [6, 6]
    assert all(n == 3 for c in prises for _, n in c.par_piece())


def test_regroupement_chauffage_et_refus_specialise():
    res = calculer([Besoin("chauffage", "Chambre 1", puissance_w=1000, circuit="Radiateurs"),
                    Besoin("chauffage", "Chambre 2", puissance_w=1500, circuit="Radiateurs"),
                    Besoin("four", "Cuisine", circuit="Gros"), Besoin("lave_linge", "Buanderie", circuit="Gros")], regles=R)
    chauf = [c for c in res.circuits if c.appareil == "chauffage"]
    assert len(chauf) == 1 and chauf[0].puissance_w == 2500 and chauf[0].calibre == 16
    assert len([c for c in res.circuits if c.appareil in ("four", "lave_linge")]) == 2
    assert any("regroupement ignoré" in a for a in res.alertes)


def test_chauffe_eau_en_heures_creuses_hors_de_la_pointe():
    besoins = [Besoin("plaque"), Besoin("four"), Besoin("chauffe_eau"), Besoin("pac", puissance_w=3000), Besoin("seche_linge"),
               Besoin("eclairage", quantite=4), Besoin("eclairage", quantite=4)]
    jour = calculer(besoins, abonnement_kva=9, regles=R)
    nuit = calculer(besoins, abonnement_kva=9, regles=R, chauffe_eau_hc=True)
    assert jour.puissance_pointe_w - nuit.puissance_pointe_w == 2400
    assert "chauffe-eau" in jour.delestables and "chauffe-eau" not in nuit.delestables
    assert "PAC" in nuit.delestables
    alerte = next(a for a in jour.alertes if a.startswith("Puissance estimée"))
    assert "délesteur" in alerte


def test_volets_regroupes_sur_un_seul_circuit_16a():
    besoins = [Besoin("volets", f"Pièce {i}", circuit="Volets roulants") for i in range(13)]
    besoins += [Besoin("eclairage", quantite=4), Besoin("eclairage", quantite=4)]
    res = calculer(besoins, regles=R)
    volets = [c for c in res.circuits if c.appareil == "volets"]
    assert len(volets) == 1 and volets[0].calibre == 16


def test_ascenseur_sur_circuit_dedie():
    res = calculer([Besoin("ascenseur"), Besoin("eclairage", quantite=4), Besoin("eclairage", quantite=4)], regles=R)
    asc = next(c for c in res.circuits if c.appareil == "ascenseur")
    assert asc.calibre == 20 and asc.section == 2.5


def test_aspiration_centralisee_sur_circuit_dedie():
    res = calculer([Besoin("aspiration"), Besoin("prises_16", quantite=4)], regles=R)
    asp = next(c for c in res.circuits if c.appareil == "aspiration")
    assert (asp.calibre, asp.section) == (16, 2.5)


def test_onduleur_photovoltaique_ne_compte_pas_dans_la_consommation():
    res = calculer([Besoin("onduleur_pv"), Besoin("chauffe_eau")], regles=R)
    ond = next(c for c in res.circuits if c.appareil == "onduleur_pv")
    assert (ond.calibre, ond.section) == (32, 6)
    seul = calculer([Besoin("chauffe_eau")], regles=R)
    assert res.puissance_pointe_w == seul.puissance_pointe_w
    assert any("parafoudre" in a for a in res.alertes)
    assert not any("Photovoltaïque" in a for a in calculer([Besoin("onduleur_pv")], parafoudre=True, regles=R).alertes)


def test_portail_motorise_sur_circuit_dedie():
    res = calculer([Besoin("portail")], regles=R)
    por = next(c for c in res.circuits if c.appareil == "portail")
    assert (por.calibre, por.section) == (16, 2.5)


def test_cables_avec_marge_couronnes_exterieur_et_terre():
    besoins = [Besoin("prises_16", piece="Séjour", quantite=4, longueur_m=25), Besoin("prises_16", piece="Chambre", quantite=4, longueur_m=25),
               Besoin("portail", piece="Extérieur", longueur_m=36)]
    res = calculer(besoins, regles=R)
    cables = {m["Désignation"]: m for m in res.materiel if m["Quantité"].startswith("≈")}
    fils = next(m for d, m in cables.items() if d.startswith("Câble / fils"))
    assert fils["Quantité"] == "≈ 55 m"                                    # 2 × 25 m + 10 % de marge
    assert fils["Calibre / réf."].startswith("au mètre : 55 m")
    ext = next(m for d, m in cables.items() if d.startswith("Câble U1000 R2V 3G2.5"))
    assert ext["Quantité"] == "≈ 40 m" and "TPC rouge" in ext["Calibre / réf."]
    assert any(m["Désignation"].startswith("Mise à la terre") for m in res.materiel)
    divisionnaire = calculer([Besoin("prises_16", quantite=2)], regles=R, divisionnaire=True)
    assert not any(m["Désignation"].startswith("Mise à la terre") for m in divisionnaire.materiel)


def test_serveur_sur_circuit_dedie_toujours_allume():
    res = calculer([Besoin("serveur")], regles=R)
    srv = next(c for c in res.circuits if c.appareil == "serveur")
    assert (srv.calibre, srv.section) == (16, 2.5)
    assert res.puissance_pointe_w == 300


def test_trier_alertes():
    from tableau.moteur import trier_alertes
    vraies, infos = trier_alertes([
        "Prises 16 A (1,5 mm²) – Bureau : Section augmentée de 1.5 à 2.5 mm² à cause de la longueur (27 m) : chute de tension 5.6 % > 5 %.",
        "Prises 16 A (1,5 mm²) – Extérieur : Section augmentée de 1.5 à 4 mm² à cause de la longueur (49 m) : chute de tension 10.2 % > 5 %.",
        "Calibres des différentiels estimés à partir des charges : à valider.",
        "Départ « RDC » : 74 A estimés."])
    assert len(infos) == 2 and len(vraies) == 2
    assert "boîte de dérivation" in vraies[0] and vraies[1].startswith("Départ")


def test_eau_de_pluie_sur_circuit_dedie():
    res = calculer([Besoin("eau_pluie")], regles=R)
    c = next(c for c in res.circuits if c.appareil == "eau_pluie")
    assert (c.calibre, c.section) == (16, 2.5)


def test_pac_triphasee_sur_differentiel_type_b_dedie():
    res = calculer([Besoin("pac_tri", longueur_m=10), Besoin("eclairage", quantite=4), Besoin("eclairage", quantite=4),
                    Besoin("prises_20", "Séjour", quantite=8)], abonnement_kva=12, alimentation="tri", regles=R)
    d = next(d for d in res.differentiels if any(c.appareil == "pac_tri" for c in d.circuits))
    assert d.type == "B" and d.dedie and len(d.circuits) == 1
