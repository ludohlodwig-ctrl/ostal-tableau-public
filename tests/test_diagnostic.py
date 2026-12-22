from tableau.diagnostic import CircuitExistant, DiffExistant, Generalites, diagnostiquer, vers_besoins


def test_installation_ancienne():
    gen = Generalites(terre="Non", parafoudre="Non")
    diffs = [DiffExistant("ID1", "AC", 40, 30), DiffExistant("G", "AC", 63, 500)]
    circuits = [CircuitExistant("1", "Fusible", 16, 1.5, "Prises", 6, "ID1", "Séjour"),          # fusible 16 A sur 1,5 : danger
                CircuitExistant("2", "Disjoncteur", 32, 6, "Plaque / cuisinière", 1, "ID1"),     # plaque sur AC
                CircuitExistant("3", "Disjoncteur", 20, 1.5, "Éclairage", 10, "G"),              # 20 A / 1,5 ; 10 points ; 500 mA
                CircuitExistant("4", "Disjoncteur", 20, 2.5, "Lave-linge", 1, "")]               # sans différentiel
    r = diagnostiquer(gen, diffs, circuits)
    textes = [(k.niveau, k.sujet, k.constat) for k in r.constats]
    assert r.constats[0].niveau == "Danger"                                    # trié par gravité
    assert any(n == "Danger" and "terre" in s.lower() for n, s, _ in textes)
    assert any(n == "Danger" and "Fusible 16 A" in t for n, _, t in textes)
    assert any(n == "Danger" and "Disjoncteur 20 A sur des fils de 1.5" in t for n, _, t in textes)
    assert any(n == "Non conforme" and "type AC" in t for n, _, t in textes)
    assert any(n == "Non conforme" and "500 mA" in t for n, _, t in textes)
    assert any(n == "Danger" and "sans différentiel" in t for n, _, t in textes)
    assert any(n == "Non conforme" and "10 points" in t for n, _, t in textes)
    assert any("Aucun différentiel de type A" in t for _, _, t in textes)


def test_installation_saine_et_conversion():
    gen = Generalites(terre="Oui", valeur_terre_ohm=30, parafoudre="Oui", liaison_sdb="Oui")
    diffs = [DiffExistant("ID1", "A", 40, 30), DiffExistant("ID2", "AC", 40, 30)]
    circuits = [CircuitExistant("1", "Disjoncteur", 16, 1.5, "Éclairage", 5, "ID1", "Séjour"),
                CircuitExistant("2", "Disjoncteur", 16, 1.5, "Éclairage", 4, "ID2", "Chambres"),
                CircuitExistant("3", "Disjoncteur", 32, 6, "Plaque / cuisinière", 1, "ID1", "Cuisine")]
    assert diagnostiquer(gen, diffs, circuits).constats == []
    lignes = vers_besoins(circuits)
    assert [l["cle"] for l in lignes] == ["eclairage", "eclairage", "plaque"] and lignes[0]["quantite"] == 5
