"""Vues de face : tableau monté rangée par rangée, coffret de communication."""
from tableau.export import etiquettes
from tableau.moteur import Besoin, calculer, charger_regles
from tableau.reseau import OptionsReseau, PieceReseau, calculer_reseau
from tableau.vue_face import _abrege, svg_coffret, svg_tableau

R = charger_regles()


def test_tableau_une_rangee_par_rangee_d_etiquettes():
    res = calculer([Besoin("prises_16", quantite=8), Besoin("eclairage", quantite=5), Besoin("plaque")], regles=R)
    rangees = etiquettes(res, R)
    svg = svg_tableau(rangees, res, R, "Essai")
    assert svg.startswith("<svg") and svg.count("<svg") == 1
    assert "Disjoncteur de branchement" in svg and "Bornier de terre" in svg
    assert svg.count(">R1<") == 1 and f">R{len(rangees)}<" in svg
    assert "20 % de réserve" in svg


def test_coffret_un_connecteur_par_prise():
    pieces = [PieceReseau("Séjour", "Séjour", rj45=2, tv=1), PieceReseau("Chambre Emma", "Chambre", rj45=1),
              PieceReseau("Extérieur", "Extérieur", rj45=0, poe=2)]
    res = calculer_reseau(pieces, OptionsReseau(grade="2TV"))
    svg = svg_coffret(res, "Essai")
    assert res.bandeau >= 6 and f"Bandeau de brassage · {res.bandeau} connecteurs" in svg
    assert "DTIo" in svg and "Répartiteur TV" in svg and "2 PoE" in svg
    assert ">Emma<" in svg
    assert _abrege("Salle de Bain") == "SdB" and _abrege("Salle de sport") == "Sport" and _abrege("Chambre Jordan") == "Jordan"


def test_detail_au_clic_et_visionneuse():
    res = calculer([Besoin("prises_16", piece="Chambre", quantite=4)], regles=R)
    svg = svg_tableau(etiquettes(res, R), res, R, "Essai")
    assert 'class="appareil" data-detail="Circuit n° ' in svg and "Branché dans : Chambre (4)" in svg
    from tableau.vue_face import html_zoomable
    page = html_zoomable(svg, 500)
    assert "height:500px" in page and svg in page and "elementsFromPoint" in page


def test_cablage_peignes_departs_et_contacteur():
    from tableau.vue_face import svg_cablage
    res = calculer([Besoin("prises_16", piece="Chambre", quantite=4), Besoin("chauffe_eau", piece="Cellier")], regles=R)
    svg = svg_cablage(etiquettes(res, R), res, R, "Essai")
    assert "Peigne ID1" in svg and "Bornier de terre" in svg and "Terre principale 16 mm²" in svg
    assert "3G1,5 · Prises" in svg and "contact HC du compteur" in svg and "Chauffe-eau" in svg


def test_dossier_pdf_avec_les_trois_dessins():
    import re
    from tableau.export import dossier_pdf
    from tableau.reseau import generer_svg_reseau
    from tableau.schema import generer_svg
    res = calculer([Besoin("prises_16", quantite=8 * 6), Besoin("eclairage", quantite=30)], regles=R)
    rr = calculer_reseau([PieceReseau("Séjour", "Séjour", rj45=2, tv=1)], OptionsReseau(grade="2TV"))
    pdf = dossier_pdf("Essai", res, R, generer_svg(res, "Essai"), rr, generer_svg_reseau(rr, "Réseau"))
    sans = dossier_pdf("Essai", res, R, generer_svg(res, "Essai"))
    pages = lambda b: len(re.findall(rb"/Type\s*/Page[^s]", b))
    assert pdf.startswith(b"%PDF") and pages(pdf) >= pages(sans) + 1     # + le coffret de communication
    assert pages(sans) >= 6                                               # vue de face et câblage inclus


def test_type_gaine_sans_exigence():
    from tableau.controle import PieceDeclaree, controler
    res = calculer([Besoin("ascenseur", piece="Ascenseur")], regles=R)
    rc = controler([PieceDeclaree("Ascenseur", "Gaine / sans exigence", 2.6)], [res], R)
    assert all(l.ok for l in rc.lignes if l.piece == "Ascenseur")


def test_brassage_et_prise_rj45():
    from tableau.vue_face import T568, svg_brassage, svg_rj45
    pieces = [PieceReseau("Séjour", "Séjour", rj45=2, tv=1), PieceReseau("Extérieur", "Extérieur", rj45=0, poe=1)]
    res = calculer_reseau(pieces, OptionsReseau(grade="2TV"))
    svg = svg_brassage(res, "Essai")
    assert "Switch port 1 ↔ Box" in svg and "Switch port 2" in svg and "Répartiteur TV, sortie 1" in svg and "Switch port 4 (PoE)" in svg
    # T568A et B ne diffèrent que par l'échange des paires orange et verte
    assert [c for c, _ in T568["A"]] == ["vert", "vert", "orange", "bleu", "bleu", "orange", "marron", "marron"]
    assert [c for c, _ in T568["B"]] == ["orange", "orange", "vert", "bleu", "bleu", "vert", "marron", "marron"]
    assert "T568B  (choisi pour cette maison)" in svg_rj45() and "T568A  (choisi pour cette maison)" in svg_rj45("A")
    assert "conseillé" not in svg_rj45()
    res_a = calculer_reseau(pieces, OptionsReseau(grade="2TV", code_rj45="A"))
    assert "Code de câblage T568A" in svg_brassage(res_a, "Essai")


def test_monophase_12_kva_au_plus_et_plaque_sur_une_phase():
    assert max(int(k) for k in R["abonnements_kva"]) == 12
    from tableau.moteur import calculer_installation
    r = calculer_installation([Besoin("plaque", piece="Cuisine", puissance_w=7200)], [], 18, False, False, R, "tri")["Principal"]
    assert any("sur une seule phase" in a and "Plaque de cuisson triphasée" in a for a in r.alertes)
    r = calculer_installation([Besoin("plaque_tri", piece="Cuisine", puissance_w=7200)], [], 18, False, False, R, "tri")["Principal"]
    assert not any("sur une seule phase" in a for a in r.alertes)


def test_chauffage_et_clim_pas_en_meme_temps():
    from tableau.moteur import calculer_installation
    b = [Besoin("pac", piece="Extérieur", puissance_w=3000, circuit="PAC chauffage"),
         Besoin("pac", piece="Extérieur", puissance_w=3000, circuit="Clim gainable"),
         Besoin("four", piece="Cuisine", puissance_w=3000)]
    r = calculer_installation(b, [], 12, False, False, R, "mono")["Principal"]
    four = 3000 * R["appareils"]["four"].get("facteur", 1.0)
    assert r.puissance_pointe_w == round(3000 * R["appareils"]["pac"].get("facteur", 1.0) + four)


def test_coffret_18_modules():
    from tableau.moteur import calculer_installation
    b = [Besoin("prises_16", piece=f"P{i}", quantite=4, circuit=f"C{i}") for i in range(45)]
    r13 = calculer_installation(b, [], 12, False, True, R, "mono")["Principal"]
    R18 = {**R, "modules_par_rangee": 18}
    r18 = calculer_installation(b, [], 12, False, True, R18, "mono")["Principal"]
    assert r13.rangees > 4 and any("les coffrets s'arrêtent à 4 rangées" in a for a in r13.alertes)
    assert r18.rangees <= 4 and not any("4 rangées" in a for a in r18.alertes)
    svg = svg_tableau(etiquettes(r18, R18), r18, R18, "Essai")
    assert f">R{r18.rangees}<" in svg and "de 18 modules" in svg


def test_reserve_repartie_sur_les_rangees():
    from tableau.moteur import calculer_installation
    b = [Besoin("prises_16", piece=f"P{i}", quantite=4, circuit=f"C{i}") for i in range(24)]
    R18 = {**R, "modules_par_rangee": 18}
    r = calculer_installation(b, [], 12, False, True, R18, "mono")["Principal"]
    rep = etiquettes(r, R18)
    bas = etiquettes(r, {**R18, "reserve_repartie": False})
    tailles = [sum(e.modules for e in x) for x in rep]
    assert len(rep) == r.rangees and max(tailles) - min(tailles) <= 6
    assert sum(tailles) == sum(sum(e.modules for e in x) for x in bas)


def test_differentiels_regle_amont():
    from tableau.moteur import calculer_installation
    b = [Besoin("prises_16", piece="Chambre", quantite=4)]
    r = calculer_installation(b, [], 12, False, False, R, "mono")["Principal"]
    assert r.calibre_branchement == 60 and all(d.calibre == 63 for d in r.differentiels)
    r6 = calculer_installation(b, [], 6, False, False, R, "mono")["Principal"]
    assert all(d.calibre == 40 for d in r6.differentiels)                 # disjoncteur de branchement 30 A
