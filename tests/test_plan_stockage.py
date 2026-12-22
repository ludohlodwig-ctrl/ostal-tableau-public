import json
import xml.etree.ElementTree as ET

from tableau.moteur import Besoin, calculer, charger_regles
from tableau.plan import generer_svg_plan, pieces_du_projet
from tableau.reseau import OptionsReseau, PieceReseau, calculer_reseau
from tableau import stockage

R = charger_regles()


def test_plan_regroupe_les_pieces_des_deux_modules():
    res = calculer([Besoin("eclairage", "Séjour", 3), Besoin("prises_16", "séjour ", 4), Besoin("four", "Cuisine"),
                    Besoin("eclairage", "Chambre", 2)], regles=R)
    rr = calculer_reseau([PieceReseau("Séjour", "Séjour", 2, 1)], OptionsReseau())
    pieces = pieces_du_projet(res, R, rr)
    sejour = next(p for p in pieces if p.nom == "Séjour")
    genres = [s.genre for s in sejour.symboles]
    assert genres.count("lumiere") == 3 and genres.count("prise") == 4
    assert genres.count("rj45") == 2 and genres.count("tv") == 1
    ET.fromstring(generer_svg_plan(pieces, "Plan & test", {"Séjour": 30}))
    ET.fromstring(generer_svg_plan([], "Vide"))


def test_enregistrement_et_sauvegarde(tmp_path, monkeypatch):
    monkeypatch.setenv("OSTAL_TABLEAU_PROJETS", str(tmp_path / "projets"))
    (tmp_path / "Sauv").mkdir()
    monkeypatch.setenv("OSTAL_SAUVEGARDE_DISQUE", str(tmp_path / "Sauv"))
    chemin, sauvegarde = stockage.enregistrer_projet({"nom": "Ma maison", "besoins": []})
    assert chemin.exists() and sauvegarde and sauvegarde.exists()
    assert json.loads(chemin.read_text(encoding="utf-8"))["nom"] == "Ma maison"
    assert stockage.lister_projets() == [chemin]


def test_sans_disque_d(tmp_path, monkeypatch):
    monkeypatch.setenv("OSTAL_TABLEAU_PROJETS", str(tmp_path / "projets"))
    monkeypatch.setenv("OSTAL_SAUVEGARDE_DISQUE", str(tmp_path / "absent"))
    monkeypatch.setenv("OSTAL_DOCUMENTS", str(tmp_path / "absent"))
    _, sauvegarde = stockage.enregistrer_projet({"nom": "X"})
    assert sauvegarde is None
    assert stockage.ranger_document("X", b"%PDF") is None


def test_plan_positions_et_fond():
    import base64, io
    from PIL import Image
    from tableau.plan import donnees_composant, disposer
    from tableau.plan_interactif import preparer_fond
    res = calculer([Besoin("eclairage", "Séjour", 2), Besoin("four", "Cuisine")], regles=R)
    pieces = pieces_du_projet(res, R)
    b = io.BytesIO()
    Image.new("RGB", (3000, 2000), "#eee").save(b, "PNG")
    fond = preparer_fond(b.getvalue())
    assert fond["largeur"] == 1600 and fond["donnees"].startswith("data:image/jpeg;base64,")
    d = donnees_composant(pieces, {}, None, fond, False)
    ident = d["symboles"][0]["id"]
    svg = generer_svg_plan(pieces, "Plan", {}, {ident: [500, 400]}, fond, False)
    root = ET.fromstring(svg)
    assert any(e.tag.endswith("image") for e in root.iter())
    assert 'cx="517.0" cy="412.0"' in svg          # symbole déplacé en (500, 400)
    assert disposer(pieces).positions.keys() == {s["id"] for s in d["symboles"]}


def test_corbeille(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setenv("OSTAL_TABLEAU_PROJETS", str(tmp_path / "projets"))
    monkeypatch.setenv("OSTAL_SAUVEGARDE_DISQUE", str(tmp_path / "absent"))
    chemin, _ = stockage.enregistrer_projet({"nom": "Vieux projet", "besoins": []})
    cible = stockage.mettre_a_la_corbeille("Vieux_projet")
    assert not chemin.exists() and cible.exists() and cible.parent.name == "corbeille"   # déplacé, pas effacé
    assert stockage.lister_projets() == []                                                # la corbeille n'est pas listée
    with pytest.raises(ValueError):
        stockage.mettre_a_la_corbeille("Vieux_projet")
    (tmp_path / "projets" / "prix_personnels.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        stockage.mettre_a_la_corbeille("prix_personnels")
