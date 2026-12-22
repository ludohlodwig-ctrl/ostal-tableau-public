"""Démarre le serveur Streamlit d'Ostal Tableau après avoir préchargé ses grosses bibliothèques.

Sans cela, Streamlit ne les charge qu'à la première ouverture de la page, qui reste blanche pendant ce temps :
mesuré le 5 décembre 2026 sur le PC de la maison (dans Ostal Garage), 3,5 s rien que pour pandas, l'antivirus analysant
chacun de ses fichiers. Préchargées ici, elles sont prêtes avant même que le port réponde ; le lanceur attend déjà le
port, donc l'attente se fait sur la tuile du portail et la page s'affiche tout de suite.

    python -m ostal_tableau.demarrage run CHEMIN/app.py --server.port …     (mêmes arguments que « streamlit »)
"""

from __future__ import annotations

import asyncio
import importlib
import sys
import warnings

PRECHARGEES = ("pandas", "pyarrow")


def precharger(modules: tuple[str, ...] = PRECHARGEES) -> list[str]:
    """Importe ``modules`` (ceux qui manquent sont ignorés) et renvoie ceux qui ont été chargés."""
    charges = []
    for nom in modules:
        try:
            importlib.import_module(nom)
        except Exception:  # noqa: BLE001 - un préchargement raté ne doit jamais empêcher le démarrage
            continue
        charges.append(nom)
    return charges


def boucle_windows() -> bool:
    """Windows : boucle asyncio « selector » au lieu de « proactor ». Avec la boucle proactor, une connexion coupée
    avant d'être acceptée (les vérifications « est-il en marche ? » d'Ostal Hub et du lanceur) peut fermer le port
    d'écoute du serveur (bogue CPython n° 93821, « Accept failed on a socket … WinError 64 ») : le programme tourne
    encore mais ne répond plus, et la tuile le montre arrêté (vu dans Ostal Tableau le 6 décembre 2026). Streamlit
    utilisait lui-même cette boucle sous Windows avant de passer à uvicorn."""
    politique = getattr(asyncio, "WindowsSelectorEventLoopPolicy", None)
    if sys.platform != "win32" or politique is None:
        return False
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)          # politiques dépréciées en Python 3.14, encore là
        asyncio.set_event_loop_policy(politique())
    return True


def main() -> None:
    boucle_windows()
    precharger()
    from streamlit.web import cli

    sys.argv[0] = "streamlit"
    cli.main(prog_name="streamlit")


if __name__ == "__main__":
    main()
