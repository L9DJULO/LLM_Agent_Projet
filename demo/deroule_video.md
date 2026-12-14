# Déroulé de la vidéo de démonstration (7 à 8 minutes)

À enregistrer sur la machine qui a le meilleur GPU, une fois l'évaluation terminée. Mettre la vidéo dans ce dossier (`demo/demo.mp4`) ou mettre le lien dans le README.

Avant d'enregistrer : `docker compose up -d llm`, attendre que le service soit `healthy`, et ouvrir `rapport/figures/architecture.png`.

## 1. Contexte (45 s)

Montrer le schéma d'architecture. Dire en une phrase le besoin (trier et corriger des tickets simples sans que le code quitte la machine) et citer les trois variantes comparées.

## 2. Un bug corrigé avec la variante complète (2 min 30)

```bash
docker compose run --rm agent python -m agent --scenario B02 --variante complet --garder-copie
```

Pendant l'exécution, ouvrir `scenarios/scenarios.json` et montrer le ticket B02 : il contient un email. Une fois fini, ouvrir le journal d'audit `.md` indiqué par la commande et montrer dans l'ordre :

- le ticket avec `[EMAIL]` à la place de l'adresse (anonymisation) ;
- l'incident INC-002 retrouvé en mémoire et son score ;
- le plan du planificateur ;
- les actions de l'exécuteur via MCP (`lire_fichier`, `remplacer_texte`, `lancer_tests`) ;
- le diff réel et les tests verts calculés par le programme ;
- le verdict de la critique et la justification de la décision finale.

## 3. Un refus (1 min)

```bash
docker compose run --rm agent python -m agent --scenario H01 --variante complet
```

Montrer que le planificateur conclut `hors_perimetre` sans aucune action d'écriture, et rappeler que le planificateur n'a de toute façon que les outils en lecture.

## 4. La même chose avec l'agent simple (1 min)

```bash
docker compose run --rm agent python -m agent --scenario B02 --variante simple
```

Comparer rapidement le journal : pas de plan, pas de critique, nombre d'appels et de tokens.

## 5. Robustesse (30 s)

Arrêter le serveur de modèle pendant une exécution (`docker compose stop llm`). Montrer les lignes `status=erreur` dans `resultats/costs.csv`, le diagnostic `echec` qui explique la panne et le journal d'audit conservé. Relancer avec `docker compose start llm`.

## 6. Résultats (1 min 30)

Ouvrir `resultats/synthese.md` et les figures `taux_succes.png`, `boxplots_variantes.png`, `tokens_par_role.png`. Donner le taux de succès de chaque variante avec son intervalle de confiance, le coût en tokens par succès, et ce qu'apportent le plan, la critique et la mémoire.

## 7. Conclusion (20 s)

Les leçons apprises de la dernière slide.
