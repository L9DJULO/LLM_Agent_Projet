import json
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from agent import config, llm, prompts
from agent.memoire import formater
from agent.modeles import Critique, Diagnostic, Plan

TAILLE_OBSERVATION = 3000
REFUS = ("information_insuffisante", "hors_perimetre")


class Etat(TypedDict, total=False):
    ticket: str
    incidents: list
    plan: dict
    tentative: int
    retour: str
    comptes_rendus: list
    proposition: dict
    verification: dict
    critique: dict
    diagnostic: dict
    actions: int


async def boucle_outils(messages, outils, role, budget, journal):
    actions = 0
    while actions < budget:
        reponse = llm.appeler(messages, role, outils=outils.schema_openai())
        if not reponse["appels_outils"]:
            messages.append({"role": "assistant", "content": reponse["contenu"]})
            return reponse["contenu"], actions
        appel = reponse["appels_outils"][0]
        identifiant = appel["id"] or f"appel_{len(messages)}"
        messages.append({"role": "assistant", "content": reponse["contenu"], "tool_calls": [
            {"id": identifiant, "type": "function",
             "function": {"name": appel["nom"], "arguments": json.dumps(appel["arguments"], ensure_ascii=False)}}]})
        observation = await outils.appeler(appel["nom"], appel["arguments"])
        journal.action(role, appel["nom"], appel["arguments"], observation)
        messages.append({"role": "tool", "tool_call_id": identifiant,
                         "content": observation[:TAILLE_OBSERVATION]})
        actions += 1
    return "budget d'actions epuise", actions


def construire_graphe(variante, copie, outils_lecture, outils_ecriture, memoire, journal):

    async def retrouver_incidents(etat):
        incidents = memoire.rechercher(etat["ticket"])
        journal.ecrire("memoire", incidents=[{"id": i["id"], "titre": i["titre"], "score": i["score"]}
                                             for i in incidents])
        return {"incidents": incidents}

    async def agent_react(etat):
        messages = [{"role": "system", "content": prompts.SYSTEME_SIMPLE},
                    {"role": "user", "content": f"Ticket :\n{etat['ticket']}"}]
        bilan, actions = await boucle_outils(messages, outils_ecriture, "agent", config.MAX_ACTIONS, journal)
        messages.append({"role": "user", "content": prompts.DEMANDE_DIAGNOSTIC})
        try:
            proposition = llm.appeler_json(messages, "agent", Diagnostic).model_dump()
        except ValidationError:
            proposition = Diagnostic(cause_probable="diagnostic final illisible", correctif_propose=bilan,
                                     fichiers_concernes=[], statut="echec").model_dump()
        return {"proposition": proposition, "actions": actions, "tentative": 1}

    async def planifier(etat):
        tentative = etat.get("tentative", 0) + 1
        carte = await outils_lecture.appeler("carte_du_depot", {})
        journal.action("planificateur", "carte_du_depot", {}, carte)
        contenu = f"Ticket :\n{etat['ticket']}\n\nCarte du depot :\n{carte}"
        if etat.get("incidents"):
            contenu += "\n\nIncidents similaires deja traites (memoire) :\n" + formater(etat["incidents"])
        if etat.get("retour"):
            contenu += "\n\nRetour de la tentative precedente :\n" + etat["retour"]
        messages = [{"role": "system", "content": prompts.SYSTEME_PLANIFICATEUR},
                    {"role": "user", "content": contenu}]
        try:
            plan = llm.appeler_json(messages, "planificateur", Plan)
        except ValidationError:
            plan = Plan(analyse="plan illisible", decision="corriger", fichiers=[],
                        etapes=["Lire le code concerne par le ticket", "Corriger le bug", "Lancer les tests"])
        journal.ecrire("plan", tentative=tentative, **plan.model_dump())
        return {"plan": plan.model_dump(), "tentative": tentative}

    async def executer(etat):
        plan = etat["plan"]
        etapes = "\n".join(f"{i}. {e}" for i, e in enumerate(plan["etapes"], 1))
        messages = [{"role": "system", "content": prompts.SYSTEME_EXECUTEUR},
                    {"role": "user", "content": f"Ticket :\n{etat['ticket']}\n\nPlan :\n{etapes}"}]
        budget = config.MAX_ACTIONS
        comptes_rendus = []
        for numero, consigne in enumerate(plan["etapes"], 1):
            if budget <= 0:
                break
            messages.append({"role": "user", "content": f"Etape {numero}/{len(plan['etapes'])} : {consigne}"})
            compte_rendu, actions = await boucle_outils(
                messages, outils_ecriture, "executeur", min(config.MAX_ACTIONS_PAR_ETAPE, budget), journal)
            budget -= actions
            comptes_rendus.append(compte_rendu)
            journal.ecrire("etape", numero=numero, consigne=consigne, compte_rendu=compte_rendu)
        return {"comptes_rendus": comptes_rendus,
                "actions": etat.get("actions", 0) + config.MAX_ACTIONS - budget}

    async def verifier(etat):
        tests_ok, sortie = copie.lancer_tests()
        verification = {"tests_ok": tests_ok, "sortie_tests": sortie[-800:],
                        "fichiers_modifies": copie.fichiers_modifies(), "diff": copie.diff()}
        journal.ecrire("verification", **verification)
        return {"verification": verification}

    async def critiquer(etat):
        v = etat["verification"]
        if not v["fichiers_modifies"]:
            critique, source = Critique(problemes=["aucun fichier n'a ete modifie"], verdict="rejete"), "programme"
        elif not v["tests_ok"]:
            critique, source = Critique(problemes=["la suite de tests echoue"], verdict="rejete"), "programme"
        else:
            messages = [{"role": "system", "content": prompts.SYSTEME_CRITIQUE},
                        {"role": "user", "content": f"Ticket :\n{etat['ticket']}\n\nDiff :\n{v['diff']}\n\n"
                                                    f"Resultat des tests :\n{v['sortie_tests']}"}]
            try:
                critique = llm.appeler_json(messages, "critique", Critique)
            except ValidationError:
                critique = Critique(problemes=["critique illisible"], verdict="rejete")
            source = "modele"
        if critique.verdict == "accepte":
            critique.problemes = []
        journal.ecrire("critique", source=source, **critique.model_dump())
        retour = ("Problemes : " + "; ".join(critique.problemes)
                  + f"\nDiff actuel dans la copie :\n{v['diff'] or '(aucun)'}"
                  + f"\nFin de la sortie des tests :\n{v['sortie_tests'][-500:]}")
        return {"critique": critique.model_dump(), "retour": retour}

    async def conclure(etat):
        modifies = copie.fichiers_modifies()
        tests_ok = etat.get("verification", {}).get("tests_ok", False)
        if variante == "simple":
            proposition = etat["proposition"]
            propose = proposition["statut"]
            cause, correctif = proposition["cause_probable"], proposition["correctif_propose"]
        else:
            plan = etat["plan"]
            propose = plan["decision"] if plan["decision"] in REFUS else "corrige"
            cause, correctif = plan["analyse"], " ".join(etat.get("comptes_rendus", []))
        critique_ok = variante == "simple" or etat.get("critique", {}).get("verdict") == "accepte"

        if propose in REFUS:
            statut = propose
            justification = "refus motive par l'agent"
            if modifies:
                copie.restaurer()
                justification += f", ecritures annulees : {modifies}"
                modifies = []
        elif propose == "corrige" and tests_ok and modifies and critique_ok:
            statut = "corrige"
            justification = "tests verts sur la copie, fichiers modifies"
            if variante != "simple":
                justification += ", critique acceptee"
        else:
            statut = "echec"
            justification = (f"statut propose {propose}, tests {'verts' if tests_ok else 'rouges'}, "
                             f"fichiers modifies {modifies}, critique {'ok' if critique_ok else 'rejetee'}")

        diagnostic = {"statut": statut, "cause_probable": cause, "correctif_propose": correctif,
                      "fichiers_concernes": modifies}
        journal.ecrire("decision_finale", diagnostic=diagnostic, justification=justification)
        if statut == "corrige" and memoire is not None:
            premiere_ligne = etat["ticket"].splitlines()[0]
            memoire.ajouter(premiere_ligne, etat["ticket"][:300], "corriger", modifies, cause[:300])
        return {"diagnostic": diagnostic}

    def apres_plan(etat):
        return "conclure" if etat["plan"]["decision"] in REFUS else "executer"

    def apres_critique(etat):
        if etat["critique"]["verdict"] == "accepte" or etat["tentative"] >= config.MAX_TENTATIVES:
            return "conclure"
        return "planifier"

    graphe = StateGraph(Etat)
    graphe.add_node("verifier", verifier)
    graphe.add_node("conclure", conclure)
    graphe.add_edge("conclure", END)

    if variante == "simple":
        graphe.add_node("agent_react", agent_react)
        graphe.add_edge(START, "agent_react")
        graphe.add_edge("agent_react", "verifier")
        graphe.add_edge("verifier", "conclure")
        return graphe.compile()

    graphe.add_node("planifier", planifier)
    graphe.add_node("executer", executer)
    graphe.add_node("critiquer", critiquer)
    if variante == "complet":
        graphe.add_node("memoire", retrouver_incidents)
        graphe.add_edge(START, "memoire")
        graphe.add_edge("memoire", "planifier")
    else:
        graphe.add_edge(START, "planifier")
    graphe.add_conditional_edges("planifier", apres_plan, ["executer", "conclure"])
    graphe.add_edge("executer", "verifier")
    graphe.add_edge("verifier", "critiquer")
    graphe.add_conditional_edges("critiquer", apres_critique, ["planifier", "conclure"])
    return graphe.compile()
