import argparse
import asyncio
import json

from agent import config
from agent.execution import traiter_ticket


def charger_scenario(identifiant):
    scenarios = json.loads((config.DOSSIER_SCENARIOS / "scenarios.json").read_text(encoding="utf-8"))
    for scenario in scenarios:
        if scenario["id"] == identifiant:
            return scenario
    raise SystemExit(f"scenario inconnu : {identifiant}")


def main():
    parser = argparse.ArgumentParser(prog="agent", description="Agent de traitement des tickets taskflow")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--ticket", help="texte du ticket")
    source.add_argument("--scenario", help="identifiant d'un scenario de scenarios/scenarios.json")
    parser.add_argument("--variante", choices=config.VARIANTES, default="complet")
    parser.add_argument("--garder-copie", action="store_true", help="ne pas supprimer la copie de travail")
    args = parser.parse_args()

    if args.scenario:
        scenario = charger_scenario(args.scenario)
        ticket, mutations, scenario_id = scenario["ticket"], scenario["mutations"], scenario["id"]
    else:
        ticket, mutations, scenario_id = args.ticket, [], "manuel"

    resultat = asyncio.run(traiter_ticket(ticket, args.variante, scenario_id, mutations))
    print(json.dumps(resultat["diagnostic"], ensure_ascii=False, indent=2))
    print(f"\nduree {resultat['duree_s']} s | appels {resultat['appels']} | tokens {resultat['tokens']}")
    print(f"journal d'audit : {resultat['audit']}")
    if args.garder_copie:
        print(f"copie de travail : {resultat['copie'].racine}")
        print(resultat["copie"].diff())
    else:
        resultat["copie"].supprimer()


if __name__ == "__main__":
    main()
