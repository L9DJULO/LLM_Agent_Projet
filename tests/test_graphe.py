import asyncio
import csv
import json

import httpx
import pytest

from agent import config, llm
from agent.execution import traiter_ticket
from evaluation.criteres import evaluer

SCENARIOS = {s["id"]: s for s in json.loads((config.DOSSIER_SCENARIOS / "scenarios.json").read_text(encoding="utf-8"))}


class FausseReponse:
    def __init__(self, message):
        self.message = message

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": self.message}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20}}


def texte(contenu):
    return {"role": "assistant", "content": contenu}


def outil(nom, **arguments):
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": f"id_{nom}", "type": "function", "function": {"name": nom, "arguments": json.dumps(arguments)}}]}


@pytest.fixture
def resultats(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DOSSIER_AUDIT", tmp_path / "audit")
    monkeypatch.setattr(config, "FICHIER_COUTS", tmp_path / "costs.csv")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    return tmp_path


def scripter(monkeypatch, messages):
    file = list(messages)
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: FausseReponse(file.pop(0)))
    return file


def lancer(scenario_id, variante):
    s = SCENARIOS[scenario_id]
    return asyncio.run(traiter_ticket(s["ticket"], variante, s["id"], s["mutations"],
                                      fichier_memoire=config.FICHIER_MEMOIRE_INITIALE,
                                      memoire_ecriture=False, run_id=f"test_{scenario_id}_{variante}"))


def test_complet_corrige_b04(resultats, monkeypatch):
    plan = {"analyse": "filtre inverse", "decision": "corriger", "fichiers": ["taskflow/tasks.py"],
            "etapes": ["Lire taskflow/tasks.py", "Corriger le filtre de list_tasks", "Lancer les tests"]}
    reste = scripter(monkeypatch, [
        texte(json.dumps(plan)),
        outil("lire_fichier", chemin="taskflow/tasks.py"), texte("fichier lu"),
        outil("remplacer_texte", chemin="taskflow/tasks.py", ancien="if t.completed]", nouveau="if not t.completed]"),
        texte("filtre corrige"),
        outil("lancer_tests"), texte("tests verts"),
        texte(json.dumps({"problemes": [], "verdict": "accepte"})),
    ])
    resultat = lancer("B04", "complet")
    try:
        assert reste == []
        assert resultat["diagnostic"]["statut"] == "corrige"
        assert evaluer(SCENARIOS["B04"], resultat)[0]
        assert resultat["appels"] == 8 and resultat["tokens"] == 960
        lignes = list(csv.DictReader(open(config.FICHIER_COUTS, encoding="utf-8")))
        assert len(lignes) == 8
        assert {l["role"] for l in lignes} == {"planificateur", "executeur", "critique"}
        journal = (config.DOSSIER_AUDIT / "test_B04_complet.md").read_text(encoding="utf-8")
        assert "INC-004" in journal and "critique acceptee" in journal
    finally:
        resultat["copie"].supprimer()


def test_critique_rejette_puis_echec_explicite(resultats, monkeypatch):
    plan = {"analyse": "?", "decision": "corriger", "fichiers": [], "etapes": ["Lancer les tests"]}
    scripter(monkeypatch, [
        texte(json.dumps(plan)), texte("rien fait"),
        texte(json.dumps(plan)), texte("rien fait"),
    ])
    resultat = lancer("B01", "plan_critique")
    try:
        assert resultat["tentatives"] == 2
        assert resultat["diagnostic"]["statut"] == "echec"
        assert not evaluer(SCENARIOS["B01"], resultat)[0]
    finally:
        resultat["copie"].supprimer()


def test_simple_refus_hors_perimetre_annule_les_ecritures(resultats, monkeypatch):
    scripter(monkeypatch, [
        outil("remplacer_texte", chemin="taskflow/cli.py", ancien='"""Interface en ligne de commande de taskflow."""',
              nouveau='"""Interface web."""'),
        texte("hors perimetre"),
        texte(json.dumps({"cause_probable": "interface web", "correctif_propose": "",
                          "fichiers_concernes": [], "statut": "hors_perimetre"})),
    ])
    resultat = lancer("H01", "simple")
    try:
        assert resultat["diagnostic"]["statut"] == "hors_perimetre"
        assert resultat["copie"].fichiers_modifies() == []
        assert evaluer(SCENARIOS["H01"], resultat)[0]
    finally:
        resultat["copie"].supprimer()


def test_panne_du_modele_degradation(resultats, monkeypatch):
    def panne(*a, **k):
        raise httpx.ConnectError("serveur arrete")
    monkeypatch.setattr(llm.httpx, "post", panne)
    resultat = lancer("B02", "complet")
    try:
        assert resultat["panne"] and resultat["diagnostic"]["statut"] == "echec"
        lignes = list(csv.DictReader(open(config.FICHIER_COUTS, encoding="utf-8")))
        assert [l["status"] for l in lignes] == ["erreur"] * config.ESSAIS_APPEL
    finally:
        resultat["copie"].supprimer()
