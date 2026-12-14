import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

from agent import config


def resumer(valeur, taille=600):
    texte = valeur if isinstance(valeur, str) else json.dumps(valeur, ensure_ascii=False)
    return texte if len(texte) <= taille else texte[:taille] + " [...]"


class Journal:
    def __init__(self, run_id):
        config.DOSSIER_AUDIT.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id
        self.chemin = config.DOSSIER_AUDIT / f"{run_id}.jsonl"
        self.chemin.write_text("", encoding="utf-8")

    def ecrire(self, evenement, **donnees):
        ligne = {"horodatage": datetime.now().isoformat(timespec="seconds"),
                 "run_id": self.run_id, "evenement": evenement, **donnees}
        with open(self.chemin, "a", encoding="utf-8") as f:
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")

    def action(self, role, outil, arguments, observation):
        self.ecrire("action", role=role, outil=outil, arguments=arguments,
                    observation=resumer(observation),
                    empreinte_observation=hashlib.sha256(str(observation).encode()).hexdigest()[:16])


def rendre_markdown(chemin):
    evenements = [json.loads(l) for l in Path(chemin).read_text(encoding="utf-8").splitlines() if l]
    if not evenements:
        return "(journal vide)"
    lignes = [f"# Journal d'audit {evenements[0]['run_id']}", ""]
    numero_action = 0
    for e in evenements:
        heure = e["horodatage"][11:]
        nom = e["evenement"]
        if nom == "debut":
            lignes += [f"**Variante** : {e['variante']}  ", f"**Modele** : {e['modele']}  ",
                       f"**Scenario** : {e['scenario_id']}  ", "", "## Ticket (anonymise)", "",
                       "```", e["ticket"], "```", ""]
        elif nom == "memoire":
            lignes.append(f"## Memoire ({heure})")
            if not e["incidents"]:
                lignes.append("Aucun incident similaire au dessus du seuil.")
            for inc in e["incidents"]:
                lignes.append(f"- {inc['id']} (score {inc['score']}) : {inc['titre']}")
            lignes.append("")
        elif nom == "plan":
            lignes += [f"## Plan, tentative {e['tentative']} ({heure})", "",
                       f"Decision : **{e['decision']}**", "", f"Analyse : {e['analyse']}", ""]
            lignes += [f"{i}. {etape}" for i, etape in enumerate(e["etapes"], 1)]
            lignes.append("")
        elif nom == "etape":
            lignes += [f"### Etape {e['numero']} : {e['consigne']}", f"Compte rendu : {e['compte_rendu']}", ""]
        elif nom == "action":
            numero_action += 1
            lignes += [f"- Action {numero_action} [{e['role']}] `{e['outil']}` "
                       f"{resumer(e['arguments'], 200)}",
                       f"  - observation : {resumer(e['observation'], 300)}"]
        elif nom == "verification":
            lignes += ["", f"## Verification par le programme ({heure})", "",
                       f"Tests : **{'verts' if e['tests_ok'] else 'rouges'}**  ",
                       f"Fichiers modifies : {e['fichiers_modifies']}", "", "```diff",
                       e["diff"] or "(aucun diff)", "```", ""]
        elif nom == "critique":
            lignes += [f"## Critique ({heure})", "", f"Verdict : **{e['verdict']}**"]
            lignes += [f"- {p}" for p in e["problemes"]]
            lignes.append("")
        elif nom == "decision_finale":
            lignes += [f"## Decision finale ({heure})", "", "```json",
                       json.dumps(e["diagnostic"], ensure_ascii=False, indent=2), "```",
                       f"Justification : {e['justification']}", ""]
        elif nom == "fin":
            lignes += ["## Bilan", "", f"- statut : {e['statut']}", f"- duree : {e['duree_s']} s",
                       f"- appels modele : {e['appels']} (erreurs : {e['erreurs']})",
                       f"- tokens : {e['tokens']}", ""]
        elif nom == "erreur":
            lignes += [f"## Erreur ({heure})", "", e["message"], ""]
    return "\n".join(lignes)


if __name__ == "__main__":
    print(rendre_markdown(sys.argv[1]))
