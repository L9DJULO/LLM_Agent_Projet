import os
from pathlib import Path

RACINE_PROJET = Path(__file__).resolve().parent.parent

LLM_URL = os.getenv("LLM_URL", "http://localhost:8080/v1")
MODELE = os.getenv("MODELE", "qwen2.5-3b-instruct")
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.3"))
TIMEOUT_APPEL = float(os.getenv("TIMEOUT_APPEL", "600"))
ESSAIS_APPEL = int(os.getenv("ESSAIS_APPEL", "3"))

DEPOT_REFERENCE = RACINE_PROJET / "depot_cible" / "taskflow"
DOSSIER_SCENARIOS = RACINE_PROJET / "scenarios"
FICHIER_MEMOIRE = Path(os.getenv("FICHIER_MEMOIRE", RACINE_PROJET / "memoire" / "incidents.json"))
FICHIER_MEMOIRE_INITIALE = RACINE_PROJET / "memoire" / "incidents_initiaux.json"
DOSSIER_RESULTATS = Path(os.getenv("DOSSIER_RESULTATS", RACINE_PROJET / "resultats"))
FICHIER_COUTS = DOSSIER_RESULTATS / "costs.csv"
DOSSIER_AUDIT = DOSSIER_RESULTATS / "audit"

MAX_ACTIONS = 12
MAX_ACTIONS_PAR_ETAPE = 4
MAX_TENTATIVES = 2
SEUIL_MEMOIRE = 0.15
VARIANTES = ("simple", "plan_critique", "complet")
