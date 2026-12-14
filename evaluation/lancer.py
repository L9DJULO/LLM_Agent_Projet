import argparse
import asyncio
import csv
import json

from agent import config
from agent.execution import traiter_ticket
from evaluation.criteres import evaluer

FICHIER_RUNS = config.DOSSIER_RESULTATS / "runs.csv"
CHAMPS = ["run_id", "scenario_id", "type", "variante", "repetition", "statut_attendu",
          "statut_obtenu", "tests_caches_ok", "succes", "duree_s", "appels", "erreurs_appel",
          "tokens", "tentatives", "actions", "panne", "detail"]


def runs_deja_faits():
    if not FICHIER_RUNS.exists():
        return set()
    with open(FICHIER_RUNS, encoding="utf-8") as f:
        return {ligne["run_id"] for ligne in csv.DictReader(f)}


def enregistrer(ligne):
    nouveau = not FICHIER_RUNS.exists()
    with open(FICHIER_RUNS, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CHAMPS)
        if nouveau:
            writer.writeheader()
        writer.writerow(ligne)


def main():
    parser = argparse.ArgumentParser(description="Evaluation des variantes sur les scenarios")
    parser.add_argument("--variantes", nargs="+", default=list(config.VARIANTES), choices=config.VARIANTES)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--scenarios", nargs="+", default=None)
    args = parser.parse_args()

    scenarios = json.loads((config.DOSSIER_SCENARIOS / "scenarios.json").read_text(encoding="utf-8"))
    if args.scenarios:
        scenarios = [s for s in scenarios if s["id"] in args.scenarios]
    config.DOSSIER_RESULTATS.mkdir(parents=True, exist_ok=True)
    faits = runs_deja_faits()
    total = len(scenarios) * len(args.variantes) * args.repetitions
    numero = 0

    for repetition in range(args.repetitions):
        for scenario in scenarios:
            for variante in args.variantes:
                numero += 1
                run_id = f"{scenario['id']}_{variante}_r{repetition}"
                if run_id in faits:
                    continue
                resultat = asyncio.run(traiter_ticket(
                    scenario["ticket"], variante, scenario["id"], scenario["mutations"],
                    graine=repetition, fichier_memoire=config.FICHIER_MEMOIRE_INITIALE,
                    memoire_ecriture=False, run_id=run_id))
                succes, tests_ok, detail = evaluer(scenario, resultat)
                resultat["copie"].supprimer()
                enregistrer({
                    "run_id": run_id, "scenario_id": scenario["id"], "type": scenario["type"],
                    "variante": variante, "repetition": repetition,
                    "statut_attendu": scenario["statut_attendu"],
                    "statut_obtenu": resultat["diagnostic"]["statut"],
                    "tests_caches_ok": "" if tests_ok is None else int(tests_ok),
                    "succes": int(succes), "duree_s": resultat["duree_s"], "appels": resultat["appels"],
                    "erreurs_appel": resultat["erreurs"], "tokens": resultat["tokens"],
                    "tentatives": resultat["tentatives"], "actions": resultat["actions"],
                    "panne": int(resultat["panne"]), "detail": detail,
                })
                print(f"[{numero}/{total}] {run_id} : {'SUCCES' if succes else 'echec'} | "
                      f"{resultat['duree_s']} s | {resultat['tokens']} tokens | {detail}", flush=True)


if __name__ == "__main__":
    main()
