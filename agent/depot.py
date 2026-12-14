import difflib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from agent import config

IGNORES = shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.egg-info")


def appliquer_mutation(racine, mutation):
    chemin = Path(racine) / mutation["fichier"]
    contenu = chemin.read_text(encoding="utf-8")
    if contenu.count(mutation["ancien"]) != 1:
        raise ValueError(f"mutation inapplicable sur {mutation['fichier']}")
    chemin.write_text(contenu.replace(mutation["ancien"], mutation["nouveau"]), encoding="utf-8")


def executer_pytest(racine, timeout=60):
    env = {**os.environ, "PYTHONPATH": str(racine), "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        resultat = subprocess.run(
            [sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"],
            cwd=racine, env=env, capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False, "pytest a depasse le temps limite"
    return resultat.returncode == 0, (resultat.stdout + resultat.stderr)[-1500:]


class CopieDeTravail:
    def __init__(self, mutations=()):
        self.dossier = Path(tempfile.mkdtemp(prefix="agent_taskflow_"))
        self.racine = self.dossier / "taskflow"
        shutil.copytree(config.DEPOT_REFERENCE, self.racine, ignore=IGNORES)
        for mutation in mutations:
            appliquer_mutation(self.racine, mutation)
        self.etat_initial = self.lire_tout()

    def lire_tout(self):
        return {
            p.relative_to(self.racine).as_posix(): p.read_text(encoding="utf-8")
            for p in self.racine.rglob("*.py") if "__pycache__" not in p.parts
        }

    def fichiers_modifies(self):
        actuel = self.lire_tout()
        chemins = set(actuel) | set(self.etat_initial)
        return sorted(c for c in chemins if actuel.get(c) != self.etat_initial.get(c))

    def diff(self):
        actuel = self.lire_tout()
        morceaux = []
        for chemin in self.fichiers_modifies():
            avant = self.etat_initial.get(chemin, "").splitlines(True)
            apres = actuel.get(chemin, "").splitlines(True)
            morceaux.append("".join(difflib.unified_diff(avant, apres, f"a/{chemin}", f"b/{chemin}")))
        return "\n".join(morceaux)

    def restaurer(self):
        for chemin in self.fichiers_modifies():
            cible = self.racine / chemin
            if chemin in self.etat_initial:
                cible.write_text(self.etat_initial[chemin], encoding="utf-8")
            else:
                cible.unlink(missing_ok=True)

    def lancer_tests(self):
        return executer_pytest(self.racine)

    def supprimer(self):
        shutil.rmtree(self.dossier, ignore_errors=True)
