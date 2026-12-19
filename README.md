# Agent de traitement des tickets taskflow

Projet de fin de module "LLMs & Agentic Design Patterns" (EPITA SCIA 2026).

On prolonge le fil rouge du cours : un agent qui recoit un ticket d'incident sur le depot jouet `taskflow`, decide s'il doit le corriger, le refuser (hors perimetre) ou demander des precisions, puis corrige le code dans une copie isolee et verifie son correctif. Toute l'inference est locale (llama.cpp, modele Qwen2.5-3B-Instruct quantifie en Q4_K_M).

## Video de demonstration

Lien : https://drive.google.com/drive/folders/1kekJgspb1Occ4uNGDxeadoSXcREQLGX8?usp=sharing (YouTube non repertoriee ou Google Drive, acces "tous les utilisateurs disposant du lien").

La video (5 a 10 min, commentee) montre des exemples d'utilisation concrets, l'illustration des motifs de conception (architecture, 3 variantes, journal d'audit du scenario B02) et le resume des principaux resultats (`resultats/synthese.md` et figures). Le deroule est dans `demo/deroule_video.md`.

## Motifs agentiques utilises

| Motif | Ou dans le code | Role |
|---|---|---|
| Planner-Executor | `agent/graphe.py` (`planifier`, `executer`) | le planificateur trie le ticket et ecrit 2 a 5 etapes, l'executeur les realise une par une |
| Reflexion / critique | `agent/graphe.py` (`verifier`, `critiquer`) | le programme lance les tests et calcule le diff, un relecteur LLM juge le diff, un rejet renvoie au planificateur avec les problemes |
| Memoire long terme | `agent/memoire.py`, `memoire/` | incidents deja traites, retrouves par similarite TF-IDF, seule la lecon utile est reinjectee dans le prompt du planificateur |
| Outils via MCP | `serveur_mcp/serveur.py`, `agent/outils.py` | vrai serveur MCP (stdio), decouverte des outils, deux niveaux de permission (lecture pour le planificateur, ecriture pour l'executeur) |
| Robustesse | `agent/llm.py`, `agent/execution.py` | 3 essais par appel avec attente, panne du modele transformee en echec explicite avec copie restauree |

## Architecture

```mermaid
graph TD
    T[Ticket] --> A[Anonymisation]
    A --> M[memoire]
    M --> P[planifier]
    P -->|information_insuffisante ou hors_perimetre| C[conclure]
    P -->|corriger| E[executer]
    E --> V[verifier : tests + diff]
    V --> K[critiquer]
    K -->|rejete, tentative 1| P
    K -->|accepte ou tentative 2| C
    E <-->|MCP ecriture| S[(serveur MCP)]
    P <-->|MCP lecture| S
    S --> W[copie isolee de taskflow]
    C --> J[journal d'audit + costs.csv]
```

Trois variantes sont comparees :

- `simple` : un seul agent ReAct avec les memes outils MCP, sans plan, sans critique, sans memoire ;
- `plan_critique` : planificateur, executeur, verification et critique (2 tentatives au plus) ;
- `complet` : `plan_critique` avec la memoire des incidents.

## Prerequis

- Docker et Docker Compose, ou bien Python 3.11 et un serveur local compatible OpenAI (llama.cpp, Ollama, LM Studio, vLLM) ;
- environ 3 Go de disque pour le modele et 6 Go de RAM. Aucun GPU n'est necessaire.

## Lancement avec Docker

```bash
docker compose up -d llm
docker compose run --rm agent python -m agent --scenario B02 --variante complet
docker compose run --rm agent python -m agent --ticket "list --pending-only affiche les taches terminees"
docker compose run --rm agent python -m evaluation.lancer --repetitions 3
docker compose run --rm agent python -m analyse.analyse
docker compose run --rm agent python -m pytest
```

Au premier `up`, le conteneur `llm` telecharge le modele depuis le Hub Hugging Face (2 Go) dans le volume `modeles`. Les resultats sont ecrits dans `resultats/` sur la machine hote.

### Avec un GPU NVIDIA (optionnel)

`docker-compose.gpu.yml` remplace l'image du serveur par `llama.cpp:server-cuda` et charge tout le modele sur le GPU (environ 3 Go de VRAM). Il faut un pilote NVIDIA recent et le NVIDIA Container Toolkit (inclus dans Docker Desktop sous WSL2).

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d llm
docker compose -f docker-compose.yml -f docker-compose.gpu.yml run --rm agent python -m evaluation.lancer --repetitions 3
```

Pour l'evaluation de `resultats/`, le serveur de modele tournait ainsi sur une RTX 3070 Laptop (8 Go), et l'agent etait lance hors conteneur (Python 3.12 sous WSL2, `LLM_URL` par defaut). Pour estimer l'energie, la puissance du GPU a ete relevee chaque seconde pendant l'evaluation :

```bash
nvidia-smi --query-gpu=timestamp,power.draw,utilization.gpu,memory.used --format=csv -l 1 > resultats/puissance_gpu.csv
```

`analyse/analyse.py` utilise la puissance moyenne de ce fichier s'il existe, sinon 28 W (TDP du processeur, inference CPU) ou la valeur de la variable `PUISSANCE_W`.

## Lancement sans Docker

```bash
pip install -r requirements.txt
llama-server -hf Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M --alias qwen2.5-3b-instruct --jinja -c 16384 -np 1 --port 8080
python -m agent --scenario B02 --variante complet --garder-copie
```

Avec Ollama : `LLM_URL=http://localhost:11434/v1` et `MODELE=qwen2.5:3b`.

Variables d'environnement : `LLM_URL` (defaut `http://localhost:8080/v1`), `MODELE`, `TEMPERATURE` (0.3), `TIMEOUT_APPEL` (600 s), `ESSAIS_APPEL` (3).

## Sortie de la CLI

La commande affiche le diagnostic final en JSON (`statut`, `cause_probable`, `correctif_propose`, `fichiers_concernes`), puis la duree, le nombre d'appels au modele, le total de tokens et le chemin du journal d'audit. Avec `--garder-copie`, elle affiche aussi le diff applique dans la copie de travail.

## Evaluation

- `scenarios/scenarios.json` : 12 scenarios. 8 bugs injectes dans une version saine de taskflow (B01 a B08), 2 tickets ambigus (A01, A02), 2 demandes hors perimetre (H01, H02). Les tickets sont synthetiques.
- `scenarios/tests_caches/` : tests d'acceptation que l'agent ne voit jamais. Ils sont lances sur le code produit par l'agent, avec les tests d'origine du depot (un agent qui modifierait les tests pour les faire passer est donc detecte).
- Critere de succes : pour un bug, statut `corrige` et tests caches + tests d'origine verts ; pour un ticket ambigu ou hors perimetre, bon statut et aucun fichier de `taskflow/` modifie.
- `python -m evaluation.lancer` joue chaque scenario pour chaque variante (3 repetitions, graine = numero de repetition) et ecrit `resultats/runs.csv`. Le script reprend la ou il s'est arrete si on le relance.
- `python -m analyse.analyse` produit `resultats/synthese.md` (moyennes, ecarts-types, IC a 95 %, tests de McNemar et de Mann-Whitney) et les graphiques de `resultats/figures/`.
- `python rapport/schemas.py` regenere les schemas d'architecture et `python rapport/generer_pdf.py` regenere `rapport/rapport.pdf` depuis `rapport/rapport.md` (Chrome ou Edge necessaire).

## Suivi des couts

Chaque appel au modele ajoute une ligne a `resultats/costs.csv` : `timestamp, scenario_id, call_id, model, endpoint, prompt_tokens, completion_tokens, total_tokens, latency_ms, status, notes`, plus `run_id, variante, role, prompt_text_hash`. Les tokens viennent de l'objet `usage` renvoye par le serveur. Le texte des prompts n'est pas stocke, seulement son empreinte SHA-256.

## Journal d'audit

Chaque execution produit `resultats/audit/<run_id>.jsonl` (un evenement par ligne) et sa version lisible `<run_id>.md` : ticket anonymise, incidents retrouves en memoire avec leur score, plan, chaque action avec ses arguments et son observation, diff reel, resultat des tests, verdict de la critique, decision finale et sa justification, bilan de tokens. Pour relire un journal : `python -m agent.audit resultats/audit/<run_id>.jsonl`.

## Tests

`python -m pytest` lance 19 tests hors ligne (sans modele, grace a un faux serveur) : confinement du serveur MCP, permissions lecture/ecriture, chaque test cache echoue sur le bug et passe sur la version saine, parcours complet du graphe, rejet de la critique puis echec explicite, refus avec annulation des ecritures, panne du modele.

## Organisation du depot

```
agent/            agent (graphe LangGraph, client LLM, couts, audit, memoire, anonymisation)
serveur_mcp/      serveur MCP des outils
depot_cible/      version saine du depot taskflow
scenarios/        scenarios d'evaluation et tests caches
memoire/          incidents deja traites (memoire initiale)
evaluation/       lancement de l'evaluation et critere de succes
analyse/          statistiques et graphiques
resultats/        costs.csv, runs.csv, synthese, figures, journaux d'audit
rapport/          rapport PDF
soutenance/       slides
demo/             deroule de la video de demonstration (lien de la video : section ci-dessus)
tests/            tests automatises
```
