import asyncio

from agent.depot import CopieDeTravail
from agent.outils import session_outils


def executer(coroutine):
    return asyncio.run(coroutine)


async def scenario_lecture(racine):
    async with session_outils(racine, "lecture") as outils:
        return (sorted(outils.disponibles),
                await outils.appeler("lire_fichier", {"chemin": "../../secret.txt"}),
                await outils.appeler("remplacer_texte", {"chemin": "taskflow/tasks.py", "ancien": "a", "nouveau": "b"}))


async def scenario_ecriture(racine):
    async with session_outils(racine, "ecriture") as outils:
        hors_zone = await outils.appeler("remplacer_texte", {"chemin": "pyproject.toml", "ancien": "taskflow", "nouveau": "x"})
        invalide = await outils.appeler("remplacer_texte", {"chemin": "taskflow/tasks.py", "ancien": "def add_task(", "nouveau": "def add_task(("})
        correct = await outils.appeler("remplacer_texte", {"chemin": "taskflow/tasks.py", "ancien": "if t.completed]", "nouveau": "if not t.completed]"})
        tests = await outils.appeler("lancer_tests", {})
        return hors_zone, invalide, correct, tests


def test_mode_lecture_ne_propose_pas_l_ecriture():
    copie = CopieDeTravail()
    try:
        noms, sortie_depot, ecriture = executer(scenario_lecture(copie.racine))
        assert noms == ["carte_du_depot", "lire_fichier", "lister_fichiers"]
        assert sortie_depot.startswith("ERREUR") and "hors du depot" in sortie_depot
        assert ecriture.startswith("ERREUR") and "non disponible" in ecriture
    finally:
        copie.supprimer()


def test_mode_ecriture_confine_et_valide():
    mutation = {"fichier": "taskflow/tasks.py", "ancien": "if not t.completed]", "nouveau": "if t.completed]"}
    copie = CopieDeTravail([mutation])
    try:
        assert not copie.lancer_tests()[0]
        hors_zone, invalide, correct, tests = executer(scenario_ecriture(copie.racine))
        assert "interdite" in hors_zone
        assert "Python valide" in invalide
        assert correct.startswith("OK")
        assert tests.startswith("SUCCES")
        assert copie.fichiers_modifies() == ["taskflow/tasks.py"]
    finally:
        copie.supprimer()
