import json
import os
import sys
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters, stdio_client

from agent import config


class Outils:
    def __init__(self, session, mode):
        self.session = session
        self.mode = mode
        self.disponibles = {}

    async def decouvrir(self):
        resultat = await self.session.list_tools()
        self.disponibles = {outil.name: outil for outil in resultat.tools}

    def schema_openai(self, noms=None):
        return [
            {"type": "function",
             "function": {"name": o.name, "description": o.description or "",
                          "parameters": o.input_schema}}
            for o in self.disponibles.values() if noms is None or o.name in noms
        ]

    async def appeler(self, nom, arguments):
        if nom not in self.disponibles:
            return f"ERREUR : outil {nom!r} non disponible en mode {self.mode}"
        if "_illisible" in arguments:
            return "ERREUR : arguments illisibles, renvoie un objet JSON valide"
        resultat = await self.session.call_tool(nom, arguments, read_timeout_seconds=120)
        morceaux = [c.text for c in resultat.content if getattr(c, "type", "") == "text"]
        if not morceaux and getattr(resultat, "structured_content", None):
            morceaux = [json.dumps(resultat.structured_content, ensure_ascii=False)]
        texte = "\n".join(morceaux)
        return f"ERREUR : {texte}" if resultat.is_error else texte


@asynccontextmanager
async def session_outils(racine, mode):
    parametres = StdioServerParameters(
        command=sys.executable,
        args=["-m", "serveur_mcp.serveur"],
        env={**os.environ, "RACINE_DEPOT": str(racine), "MODE_OUTILS": mode,
             "PYTHONPATH": str(config.RACINE_PROJET)},
        cwd=str(config.RACINE_PROJET),
    )
    with open(os.devnull, "w") as journal_serveur:
        async with stdio_client(parametres, errlog=journal_serveur) as (lecture, ecriture):
            async with ClientSession(lecture, ecriture) as session:
                await session.initialize()
                outils = Outils(session, mode)
                await outils.decouvrir()
                yield outils
