from agent import config
from agent.memoire import Memoire
from agent.vie_privee import anonymiser


def test_anonymisation():
    texte = anonymiser("Signale par camille.durand@exemple.fr, tel 06 12 34 56 78, token=abc123 depuis 10.0.0.12")
    assert "camille" not in texte and "[EMAIL]" in texte
    assert "[TELEPHONE]" in texte and "[IP]" in texte
    assert "abc123" not in texte


def test_memoire_retrouve_l_incident_proche():
    memoire = Memoire(config.FICHIER_MEMOIRE_INITIALE, ecriture=False)
    incidents = memoire.rechercher("L'export CSV est casse des qu'un titre contient une virgule")
    assert incidents and incidents[0]["id"] == "INC-002"


def test_memoire_lecture_seule_ne_change_rien(tmp_path):
    chemin = tmp_path / "incidents.json"
    memoire = Memoire(chemin, ecriture=False)
    memoire.ajouter("t", "r", "corriger", [], "l")
    assert not chemin.exists()
