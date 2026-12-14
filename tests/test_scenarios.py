import json

import pytest

from agent import config
from agent.depot import CopieDeTravail
from evaluation.criteres import verifier_correctif

SCENARIOS = json.loads((config.DOSSIER_SCENARIOS / "scenarios.json").read_text(encoding="utf-8"))
BUGS = [s for s in SCENARIOS if s["type"] == "bug"]


def test_douze_scenarios_aux_identifiants_uniques():
    assert len(SCENARIOS) == 12
    assert len({s["id"] for s in SCENARIOS}) == 12


def test_depot_de_reference_vert():
    copie = CopieDeTravail()
    try:
        assert copie.lancer_tests()[0]
    finally:
        copie.supprimer()


@pytest.mark.parametrize("scenario", BUGS, ids=[s["id"] for s in BUGS])
def test_test_cache_echoue_sur_le_bug_et_passe_sur_la_reference(scenario):
    reference = CopieDeTravail()
    avec_bug = CopieDeTravail(scenario["mutations"])
    try:
        assert verifier_correctif(reference, scenario["test_cache"])[0]
        assert not verifier_correctif(avec_bug, scenario["test_cache"])[0]
    finally:
        reference.supprimer()
        avec_bug.supprimer()
