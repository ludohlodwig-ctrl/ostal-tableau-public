from tableau.moteur import Besoin, calculer_installation, charger_regles

R = charger_regles()


def _installation(alimentation="tri"):
    b = [Besoin("plaque", "Cuisine"), Besoin("eclairage", "Séjour", 6), Besoin("prises_16", "Séjour", 6),
         Besoin("chauffe_eau", "Cellier"),
         Besoin("poste_souder", "Atelier", tableau="Annexe"), Besoin("compresseur", "Atelier", tableau="Annexe"),
         Besoin("prises_16", "Atelier", 4, tableau="Annexe")]
    return calculer_installation(b, [{"nom": "Annexe", "distance": 40}], 18, regles=R, alimentation=alimentation)


def test_phase_chargee_de_l_annexe_sur_une_phase_libre_de_la_maison():
    r = _installation()
    annexe, maison = r["Annexe"], r["Principal"]
    plus = max(annexe.charges_phases, key=annexe.charges_phases.get)
    soudure = next(c for c in annexe.circuits if c.appareil == "poste_souder")
    assert soudure.phase == plus == "L3"                       # L3 : la seule phase sans gros appareil à la maison
    for c in annexe.circuits:                                   # charges et phases des circuits restent cohérentes
        assert annexe.charges_phases[c.phase] > 0
    assert maison.charges_phases == {"L1": 20.0, "L2": 30.6, "L3": 25.6}
    depart = next(c for c in maison.circuits if c.appareil == "divisionnaire")
    assert "L1 → L1" in depart.notes[-1]
    alerte = [a for a in maison.alertes if a.startswith("Phases déséquilibrées")]
    assert alerte == ["Phases déséquilibrées (L1 20.0 A, L2 30.6 A, L3 25.6 A) : déplacer des circuits "
                      "d'un différentiel à l'autre pour mieux répartir."]          # recalculée, une seule fois


def test_monophase_inchange():
    r = _installation("mono")
    assert not r["Principal"].charges_phases and all(c.phase == "" for c in r["Annexe"].circuits)
