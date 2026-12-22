import xml.etree.ElementTree as ET

from tableau.export import dossier_pdf, etiquettes, etiquettes_pdf, svg_etiquettes
from tableau.moteur import Besoin, calculer, charger_regles
from tableau.reseau import OptionsReseau, PieceReseau, calculer_reseau, generer_svg_reseau
from tableau.schema import generer_svg

R = charger_regles()


def maison(**kw):
    besoins = [Besoin("eclairage", "Séjour", 5), Besoin("eclairage", "Chambres", 4),
               Besoin("prises_16", "Séjour", 7), Besoin("plaque", "Cuisine"), Besoin("lave_linge", "Buanderie"),
               Besoin("chauffe_eau", "Buanderie")]
    return calculer(besoins, parafoudre=True, regles=R, **kw)


def test_etiquettes_rangees_respectent_la_largeur():
    res = maison()
    rangees = etiquettes(res, R)
    assert rangees
    for r in rangees:
        assert sum(e.modules for e in r) <= R["modules_par_rangee"]
    titres = [e.titre for r in rangees for e in r]
    assert "Parafoudre" in titres and "Contact. HC" in titres
    assert sum(1 for t in titres if t.startswith("ID")) == len(res.differentiels)
    ET.fromstring(svg_etiquettes(rangees, R))


def test_dossier_pdf_complet():
    res = maison()
    rr = calculer_reseau([PieceReseau("Séjour", "Séjour", 2, 1)], OptionsReseau())
    pdf = dossier_pdf("Test & maison", res, R, generer_svg(res), rr, generer_svg_reseau(rr))
    assert pdf[:5] == b"%PDF-" and len(pdf) > 10000


def test_pdf_tri_et_etiquettes_seules():
    res = calculer([Besoin("plaque_tri"), Besoin("eclairage", quantite=3), Besoin("eclairage", quantite=3)],
                   alimentation="tri", abonnement_kva=12, regles=R)
    assert dossier_pdf("Tri", res, R, generer_svg(res))[:5] == b"%PDF-"
    assert etiquettes_pdf("Tri", res, R)[:5] == b"%PDF-"
