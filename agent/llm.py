import hashlib
import json
import time

import httpx

from agent import config, couts


class ErreurLLM(Exception):
    pass


def empreinte(messages):
    texte = json.dumps(messages, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()[:16]


def lire_appels_outils(message):
    appels = []
    for appel in message.get("tool_calls") or []:
        arguments = appel["function"].get("arguments") or "{}"
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError:
                arguments = {"_illisible": arguments}
        appels.append({"id": appel.get("id", ""), "nom": appel["function"]["name"],
                       "arguments": arguments})
    return appels


def appeler(messages, role, outils=None, schema=None):
    endpoint = f"{config.LLM_URL}/chat/completions"
    corps = {
        "model": config.MODELE,
        "messages": messages,
        "temperature": config.TEMPERATURE,
        "seed": couts.CONTEXTE["graine"],
    }
    if outils:
        corps["tools"] = outils
    if schema:
        corps["response_format"] = {"type": "json_schema",
                                    "json_schema": {"name": "reponse", "schema": schema}}
    hash_prompt = empreinte(messages)

    for essai in range(1, config.ESSAIS_APPEL + 1):
        debut = time.perf_counter()
        try:
            reponse = httpx.post(endpoint, json=corps, timeout=config.TIMEOUT_APPEL)
            reponse.raise_for_status()
            donnees = reponse.json()
            message = donnees["choices"][0]["message"]
        except (httpx.HTTPError, KeyError, ValueError) as erreur:
            latence = (time.perf_counter() - debut) * 1000
            couts.enregistrer(role, endpoint, 0, 0, latence, "erreur", hash_prompt,
                              f"essai {essai} : {type(erreur).__name__}")
            definitive = isinstance(erreur, httpx.HTTPStatusError) and erreur.response.status_code < 500
            if definitive or essai == config.ESSAIS_APPEL:
                raise ErreurLLM(f"appel {role} impossible apres {essai} essai(s) : {erreur}")
            time.sleep(2 ** essai)
            continue

        latence = (time.perf_counter() - debut) * 1000
        usage = donnees.get("usage") or {}
        notes = f"essai {essai}" if essai > 1 else ""
        if not usage:
            notes = (notes + " usage absent").strip()
        couts.enregistrer(role, endpoint, usage.get("prompt_tokens", 0),
                          usage.get("completion_tokens", 0), latence, "ok", hash_prompt, notes)
        return {"contenu": message.get("content") or "",
                "appels_outils": lire_appels_outils(message)}


def appeler_json(messages, role, modele_pydantic):
    reponse = appeler(messages, role, schema=modele_pydantic.model_json_schema())
    return modele_pydantic.model_validate_json(reponse["contenu"])
