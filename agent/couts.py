import csv
from datetime import datetime

from agent import config

CHAMPS = [
    "timestamp", "scenario_id", "call_id", "model", "endpoint",
    "prompt_tokens", "completion_tokens", "total_tokens", "latency_ms",
    "status", "notes", "run_id", "variante", "role", "prompt_text_hash",
]

CONTEXTE = {
    "run_id": "manuel",
    "scenario_id": "manuel",
    "variante": "",
    "graine": 0,
    "numero_appel": 0,
    "appels": 0,
    "erreurs": 0,
    "tokens": 0,
}


def demarrer_run(run_id, scenario_id, variante, graine=0):
    CONTEXTE.update(run_id=run_id, scenario_id=scenario_id, variante=variante,
                    graine=graine, numero_appel=0, appels=0, erreurs=0, tokens=0)


def enregistrer(role, endpoint, prompt_tokens, completion_tokens, latency_ms,
                status, empreinte, notes=""):
    CONTEXTE["numero_appel"] += 1
    total = prompt_tokens + completion_tokens
    if status == "ok":
        CONTEXTE["appels"] += 1
        CONTEXTE["tokens"] += total
    else:
        CONTEXTE["erreurs"] += 1
    ligne = {
        "timestamp": datetime.now().isoformat(timespec="milliseconds"),
        "scenario_id": CONTEXTE["scenario_id"],
        "call_id": f"{CONTEXTE['run_id']}-{CONTEXTE['numero_appel']:03d}",
        "model": config.MODELE,
        "endpoint": endpoint,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total,
        "latency_ms": round(latency_ms),
        "status": status,
        "notes": notes,
        "run_id": CONTEXTE["run_id"],
        "variante": CONTEXTE["variante"],
        "role": role,
        "prompt_text_hash": empreinte,
    }
    config.FICHIER_COUTS.parent.mkdir(parents=True, exist_ok=True)
    nouveau = not config.FICHIER_COUTS.exists()
    with open(config.FICHIER_COUTS, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CHAMPS)
        if nouveau:
            writer.writeheader()
        writer.writerow(ligne)
