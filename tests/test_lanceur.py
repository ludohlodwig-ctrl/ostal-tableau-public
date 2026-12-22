from ostal_tableau.lanceur import pids_dans_netstat

SORTIE = """
Connexions actives

  Proto  Adresse locale         Adresse distante       État           PID
  TCP    0.0.0.0:135            0.0.0.0:0              LISTENING       1012
  TCP    127.0.0.1:8510         0.0.0.0:0              À L'ÉCOUTE      7744
  TCP    127.0.0.1:8510         127.0.0.1:52144        ESTABLISHED     7744
  TCP    127.0.0.1:52144        127.0.0.1:8510         ESTABLISHED     9120
  TCP    127.0.0.1:5260         0.0.0.0:0              ABHÖREN         4312
  TCP    [::1]:5260             [::]:0                 LISTENING       4312
"""


def test_processus_en_ecoute_quelle_que_soit_la_langue():
    assert pids_dans_netstat(SORTIE, 8510) == [7744]       # « À L'ÉCOUTE » (Windows en français)
    assert pids_dans_netstat(SORTIE, 5260) == [4312]       # allemand et IPv6, sans doublon
    assert pids_dans_netstat(SORTIE, 52144) == []          # une connexion établie n'est pas une écoute
    assert pids_dans_netstat(SORTIE, 9999) == []
