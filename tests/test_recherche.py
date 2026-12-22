import json
import threading
import http.client
import socket

from ostal_tableau import recherche


def projet(dossier):
    (dossier / "Maison.json").write_text(json.dumps({
        "nom": "Maison", "besoins": [{"Pièce": "Séjour", "Appareil": "Éclairage", "Quantité": 5},
                                     {"Pièce": "Cuisine", "Appareil": "Four", "Quantité": 1}],
        "reseau": [{"Pièce": "Bureau", "RJ45": 2}], "diagnostic": {"circuits": [{"Repère": "1"}]}}), encoding="utf-8")


def test_chercher_sans_accents(tmp_path):
    projet(tmp_path)
    r, tronque = recherche.chercher("sejour", 20, 8510, tmp_path)
    assert {x["type"] for x in r} == {"piece", "appareil"} and not tronque
    assert all(x["lien"].startswith("http://localhost:8510/?projet=Maison") for x in r)
    assert recherche.chercher("bureau", 20, 8510, tmp_path)[0][0]["titre"] == "Bureau"
    assert recherche.chercher("diagnostic", 20, 8510, tmp_path)[0][0]["type"] == "diagnostic"
    assert recherche.chercher("", 20, 8510, tmp_path) == ([], False)
    r, tronque = recherche.chercher("maison", 1, 8510, tmp_path)
    assert len(r) == 1 and tronque


def test_route_et_securite(tmp_path, monkeypatch):
    projet(tmp_path)
    monkeypatch.setattr(recherche, "dossier_projets", lambda: tmp_path)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    serveur = recherche.ThreadingHTTPServer(("127.0.0.1", port), recherche.Gestionnaire)
    serveur.port_appli = 8510
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    try:
        def get(entetes):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("GET", "/ostal/recherche?q=four&limite=5&mode=simple", headers=entetes)
            r = c.getresponse()
            return r.status, r.read()
        code, corps = get({"X-Ostal": "1"})
        assert code == 200 and json.loads(corps)["resultats"][0]["titre"] == "Four – Cuisine"
        assert get({})[0] == 403
        assert get({"X-Ostal": "1", "Origin": "http://exemple.fr"})[0] == 403
        assert get({"X-Ostal": "1", "Host": "exemple.fr"})[0] == 403
    finally:
        serveur.shutdown()
