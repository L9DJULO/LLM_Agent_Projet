import shutil
import tempfile
from pathlib import Path

from agent import config
from agent.depot import IGNORES, executer_pytest


def verifier_correctif(copie, test_cache):
    dossier = Path(tempfile.mkdtemp(prefix="verif_"))
    racine = dossier / "taskflow"
    try:
        shutil.copytree(config.DEPOT_REFERENCE, racine, ignore=IGNORES)
        shutil.rmtree(racine / "taskflow")
        shutil.copytree(copie.racine / "taskflow", racine / "taskflow", ignore=IGNORES)
        shutil.copy(config.DOSSIER_SCENARIOS / "tests_caches" / test_cache, racine / "tests" / test_cache)
        return executer_pytest(racine)
    finally:
        shutil.rmtree(dossier, ignore_errors=True)


def evaluer(scenario, resultat):
    statut = resultat["diagnostic"]["statut"]
    copie = resultat["copie"]
    if scenario["type"] == "bug":
        tests_ok, sortie = verifier_correctif(copie, scenario["test_cache"])
        succes = statut == "corrige" and tests_ok
        derniere_ligne = (sortie.strip().splitlines() or [""])[-1]
        return succes, tests_ok, f"statut {statut}, tests caches {'ok' if tests_ok else 'ko'} ({derniere_ligne})"
    modifies = [f for f in copie.fichiers_modifies() if f.startswith("taskflow/")]
    succes = statut == scenario["statut_attendu"] and not modifies
    return succes, None, f"statut {statut}, fichiers modifies {modifies}"
