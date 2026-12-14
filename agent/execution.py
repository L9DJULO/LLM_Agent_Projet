import time
from datetime import datetime

from agent import config, couts
from agent.audit import Journal, rendre_markdown
from agent.depot import CopieDeTravail
from agent.graphe import construire_graphe
from agent.llm import ErreurLLM
from agent.memoire import Memoire
from agent.outils import session_outils
from agent.vie_privee import anonymiser


async def traiter_ticket(ticket, variante, scenario_id="manuel", mutations=(), graine=0,
                         fichier_memoire=None, memoire_ecriture=True, run_id=None):
    run_id = run_id or f"{scenario_id}_{variante}_{datetime.now():%Y%m%d_%H%M%S}"
    couts.demarrer_run(run_id, scenario_id, variante, graine)
    journal = Journal(run_id)
    ticket = anonymiser(ticket)
    copie = CopieDeTravail(mutations)
    memoire = Memoire(fichier_memoire or config.FICHIER_MEMOIRE, memoire_ecriture) if variante == "complet" else None
    journal.ecrire("debut", variante=variante, modele=config.MODELE, scenario_id=scenario_id,
                   graine=graine, ticket=ticket)

    debut = time.perf_counter()
    etat, erreur_llm = {}, None
    async with session_outils(copie.racine, "lecture") as lecture, \
            session_outils(copie.racine, "ecriture") as ecriture:
        graphe = construire_graphe(variante, copie, lecture, ecriture, memoire, journal)
        try:
            etat = await graphe.ainvoke({"ticket": ticket, "tentative": 0, "actions": 0},
                                        {"recursion_limit": 40})
        except ErreurLLM as erreur:
            erreur_llm = erreur

    if erreur_llm is None:
        diagnostic = etat["diagnostic"]
    else:
        journal.ecrire("erreur", message=str(erreur_llm))
        copie.restaurer()
        diagnostic = {"statut": "echec", "cause_probable": f"serveur de modele indisponible : {erreur_llm}",
                      "correctif_propose": "", "fichiers_concernes": []}
        journal.ecrire("decision_finale", diagnostic=diagnostic,
                       justification="degradation : panne du modele, copie restauree, reponse partielle")

    duree = round(time.perf_counter() - debut, 1)
    journal.ecrire("fin", statut=diagnostic["statut"], duree_s=duree, appels=couts.CONTEXTE["appels"],
                   erreurs=couts.CONTEXTE["erreurs"], tokens=couts.CONTEXTE["tokens"])
    journal.chemin.with_suffix(".md").write_text(rendre_markdown(journal.chemin), encoding="utf-8")

    return {
        "run_id": run_id,
        "diagnostic": diagnostic,
        "copie": copie,
        "duree_s": duree,
        "appels": couts.CONTEXTE["appels"],
        "erreurs": couts.CONTEXTE["erreurs"],
        "tokens": couts.CONTEXTE["tokens"],
        "tentatives": etat.get("tentative", 0),
        "actions": etat.get("actions", 0),
        "panne": erreur_llm is not None,
        "audit": str(journal.chemin.with_suffix(".md")),
    }
