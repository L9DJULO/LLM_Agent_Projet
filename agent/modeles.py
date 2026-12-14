from typing import Literal

from pydantic import BaseModel, Field

Statut = Literal["corrige", "information_insuffisante", "hors_perimetre", "echec"]


class Plan(BaseModel):
    analyse: str
    decision: Literal["corriger", "information_insuffisante", "hors_perimetre"]
    fichiers: list[str] = Field(max_length=3)
    etapes: list[str] = Field(max_length=5)


class Critique(BaseModel):
    problemes: list[str] = Field(max_length=4)
    verdict: Literal["accepte", "rejete"]


class Diagnostic(BaseModel):
    cause_probable: str
    correctif_propose: str
    fichiers_concernes: list[str]
    statut: Statut
