import json
from datetime import date

from tableau.carnet import (A_JOUR, BIENTOT, EN_RETARD, TYPE_TERRE, TYPE_TEST, Carnet, ajouter, ajouter_mois,
                            carnet_depuis_dict, carnet_vers_dict, csv_carnet, dernier_test, derniere_terre, du_plus_recent,
                            prochaine_echeance, rappel_test, statut, supprimer, texte_terre)
from tableau.export import dossier_pdf
from tableau.moteur import Besoin, calculer, charger_regles
from tableau.schema import generer_svg

R = charger_regles()


def test_ajouter_mois_fin_de_mois():
    assert ajouter_mois(date(2026, 1, 15), 6) == date(2026, 7, 15)
    assert ajouter_mois(date(2026, 8, 31), 6) == date(2027, 2, 28)
    assert ajouter_mois(date(2023, 8, 31), 6) == date(2024, 2, 29)
    assert ajouter_mois(date(2026, 11, 30), 3) == date(2027, 2, 28)


def test_prochaine_echeance_et_statuts():
    dernier = date(2026, 1, 10)
    prochain = prochaine_echeance(dernier)               # 6 mois par défaut
    assert prochain == date(2026, 7, 10)
    assert prochaine_echeance(dernier, 12) == date(2027, 1, 10)
    assert prochaine_echeance(None) is None
    assert statut(prochain, date(2026, 3, 1)) == A_JOUR
    assert statut(prochain, date(2026, 6, 10)) == A_JOUR            # 30 jours restants : pas encore « bientôt »
    assert statut(prochain, date(2026, 6, 11)) == BIENTOT           # 29 jours
    assert statut(prochain, date(2026, 7, 10)) == BIENTOT           # le jour même
    assert statut(prochain, date(2026, 7, 11)) == EN_RETARD
    assert statut(None) == EN_RETARD


def test_rappel_sans_test_puis_avec_test():
    c = Carnet()
    r = rappel_test(c, date(2026, 12, 13))
    assert r.dernier is None and r.prochain is None and r.statut == EN_RETARD and "Aucun test" in r.message
    ajouter(c, date(2026, 5, 1), TYPE_TEST)
    ajouter(c, date(2026, 9, 1), TYPE_TEST)
    ajouter(c, date(2026, 11, 1), "Mesure de terre", valeur=60, unite="Ω")      # ne compte pas comme test
    assert dernier_test(c) == date(2026, 9, 1)
    r = rappel_test(c, date(2026, 12, 13))
    assert r.prochain == date(2027, 3, 1) and r.statut == A_JOUR and r.jours_restants == 78
    c.frequence_mois = 3
    r = rappel_test(c, date(2026, 12, 13))
    assert r.prochain == date(2026, 12, 1) and r.statut == EN_RETARD and r.jours_restants == -12


def test_journal_ordre_et_suppression():
    c = Carnet()
    a = ajouter(c, date(2026, 3, 1), "Autre")
    b = ajouter(c, date(2026, 5, 1), "Autre")
    d = ajouter(c, date(2026, 3, 1), "Autre")
    assert [i.id for i in du_plus_recent(c)] == [b.id, d.id, a.id]
    assert supprimer(c, b.id) and not supprimer(c, b.id)
    assert len(c.interventions) == 2
    assert ajouter(c, date(2026, 1, 1), "n'importe quoi").type == "Autre"


def test_terre():
    c = Carnet()
    assert derniere_terre(c) is None and "Aucune" in texte_terre(c)
    ajouter(c, date(2026, 1, 1), TYPE_TERRE, valeur=120, unite="Ω")
    ajouter(c, date(2026, 6, 1), TYPE_TERRE, valeur=48.5, unite="Ω")
    ajouter(c, date(2026, 9, 1), TYPE_TERRE)                         # sans valeur : ignorée
    assert derniere_terre(c).valeur == 48.5
    assert "48.5 Ω" in texte_terre(c) and "01/06/2026" in texte_terre(c)


def test_serialisation_aller_retour():
    c = Carnet(frequence_mois=4)
    ajouter(c, date(2026, 6, 1), TYPE_TERRE, "Terre", 48.5, "Ω", "Moi", "Piquet neuf")
    ajouter(c, date(2026, 7, 1), TYPE_TEST)
    texte = json.dumps(carnet_vers_dict(c), ensure_ascii=False)       # doit passer dans le JSON du projet
    c2 = carnet_depuis_dict(json.loads(texte))
    assert c2 == c


def test_ancien_projet_sans_carnet():
    for ancien in (None, {}, "n'importe quoi", {"interventions": None}):
        c = carnet_depuis_dict(ancien)
        assert c.interventions == [] and c.frequence_mois == 6 and not c


def test_carnet_abime_ne_plante_pas():
    c = carnet_depuis_dict({"frequence_mois": "abc", "interventions": [
        {"date": "pas une date"}, 42, {"date": "2026-02-03", "type": "inconnu", "valeur": "x"},
        {"id": "a", "date": "2026-02-04"}, {"id": "a", "date": "2026-02-05"}]})
    assert c.frequence_mois == 6 and len(c.interventions) == 3
    assert c.interventions[0].type == "Autre" and c.interventions[0].valeur is None
    assert len({i.id for i in c.interventions}) == 3
    assert carnet_depuis_dict({"frequence_mois": 999}).frequence_mois == 60
    assert carnet_depuis_dict({"frequence_mois": 0}).frequence_mois == 1


def test_export_csv():
    c = Carnet()
    ajouter(c, date(2026, 1, 5), TYPE_TEST, par="Moi", note="Tous OK")
    ajouter(c, date(2026, 6, 1), TYPE_TERRE, "Terre; piquet", 48.5, "Ω", note="=1+1")
    lignes = csv_carnet(c).splitlines()
    assert lignes[0] == "Date;Type;Circuit ou appareil;Valeur mesurée;Unité;Fait par;Note"
    assert lignes[1] == '01/06/2026;Mesure de terre;"Terre; piquet";48,5;Ω;;\'=1+1'      # récent d'abord, formule neutralisée
    assert lignes[2] == "05/01/2026;Test des différentiels;;;;Moi;Tous OK"
    assert len(lignes) == 3
    assert csv_carnet(Carnet()).count("\n") == 1                    # en-tête seul


def test_page_pdf_seulement_si_carnet_non_vide():
    res = calculer([Besoin("eclairage", quantite=3), Besoin("eclairage", quantite=3)], regles=R)
    vide = dossier_pdf("Test", res, R, generer_svg(res), carnet=Carnet())
    sans = dossier_pdf("Test", res, R, generer_svg(res))
    c = Carnet()
    ajouter(c, date(2026, 6, 1), TYPE_TEST, "Tous", None, "", "Moi", "RAS")
    avec = dossier_pdf("Test", res, R, generer_svg(res), carnet=c)
    assert avec[:5] == b"%PDF-"
    assert len(vide) == len(sans)                                   # carnet vide : pas de page en plus
    assert len(avec) > len(sans)
