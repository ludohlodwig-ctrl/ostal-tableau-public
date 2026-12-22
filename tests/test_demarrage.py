"""Démarrage de Streamlit précédé du préchargement de pandas."""

import sys
from unittest import mock

from ostal_tableau import demarrage, lanceur


def test_modules_absents_ignores():
    assert demarrage.precharger(("json", "module_qui_n_existe_pas_ostal")) == ["json"]


def test_main_precharge_puis_passe_les_arguments_a_streamlit():
    appels = []
    arguments = ["ostal_tableau/demarrage.py", "run", "app.py", "--server.port", "8510"]
    with mock.patch.object(demarrage, "precharger", side_effect=lambda: appels.append("precharger")), \
            mock.patch("streamlit.web.cli.main", side_effect=lambda **k: appels.append(("streamlit", list(sys.argv), k))), \
            mock.patch.object(sys, "argv", arguments):
        demarrage.main()
    assert appels == ["precharger", ("streamlit", ["streamlit", "run", "app.py", "--server.port", "8510"],
                                     {"prog_name": "streamlit"})]


def test_le_lanceur_passe_par_le_prechargement(tmp_path):
    with mock.patch.object(lanceur, "_lancer") as lancer, mock.patch.object(lanceur, "en_marche", side_effect=[False, True, True]), \
            mock.patch.object(lanceur, "FICHIER_PID", tmp_path / "pid"):
        lancer.return_value.pid = 5
        lancer.return_value.poll.return_value = None
        assert lanceur.demarrer(8510, port_recherche=0) == 0
    commande = lancer.call_args.args[0]
    assert commande[1:4] == ["-m", "ostal_tableau.demarrage", "run"]
    assert commande[4].endswith("app.py")


def test_boucle_selector_sous_windows_rien_ailleurs():
    import asyncio

    class Politique:
        pass

    with mock.patch.object(sys, "platform", "win32"), \
            mock.patch.object(asyncio, "WindowsSelectorEventLoopPolicy", Politique, create=True), \
            mock.patch.object(asyncio, "set_event_loop_policy") as poser:
        assert demarrage.boucle_windows()
    assert isinstance(poser.call_args.args[0], Politique)
    with mock.patch.object(sys, "platform", "linux"), mock.patch.object(asyncio, "set_event_loop_policy") as poser:
        assert not demarrage.boucle_windows()
    poser.assert_not_called()
