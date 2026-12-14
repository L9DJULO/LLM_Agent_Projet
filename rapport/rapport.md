# Agentification du traitement des tickets d'incident sur le dépôt taskflow

**Projet de fin de module LLMs & Agentic Design Patterns, EPITA SCIA 2026**

Groupe : Clement Castiglione, Jules Lange, William PARKER, Arthur Goullet-De-Rugy

Responsable du cours : Julien Perez. Rendu du 20 décembre 2026.

## 1. Cas d'usage et pertinence

### 1.1 Le besoin

Dans une équipe de développement, chaque ticket d'incident passe par les mêmes étapes : comprendre la demande, décider si elle relève vraiment d'un bug, retrouver le code concerné, corriger, relancer les tests, documenter. Une partie importante de ces tickets est simple (condition inversée, champ oublié, cas limite non géré), mais elle consomme quand même du temps de développeur. Une étude de l'université de Cambridge souvent citée (Britton et al., 2013) estime que les développeurs passent environ la moitié de leur temps de programmation à déboguer.

Nous avons choisi de prolonger le fil rouge du cours : un agent qui traite les tickets du dépôt jouet `taskflow` (bibliothèque Python de suivi de tâches avec une CLI). L'agent doit :

1. trier le ticket : bug à corriger, demande ambiguë (il manque un critère), ou demande hors périmètre ;
2. pour un bug, localiser le code, le corriger dans une copie isolée et vérifier que les tests passent ;
3. laisser une trace qu'un relecteur humain peut vérifier avant d'intégrer le correctif.

### 1.2 Pourquoi ce besoin est réel

- **Données publiques sur la tâche.** SWE-bench (Jimenez et al., ICLR 2024) a construit un jeu de 2294 tickets GitHub réels avec leurs tests de validation : c'est exactement notre tâche (ticket en entrée, correctif validé par des tests cachés), et c'est devenu le banc d'essai de référence des agents de code. Notre protocole reprend son principe des tests cachés.
- **Le choix d'architecture compte.** SWE-agent (Yang et al., 2024) montre que la conception de l'interface entre l'agent et ses outils change fortement les résultats, et Agentless (Xia et al., 2024) montre qu'une chaîne simple et bien structurée peut rivaliser avec des agents plus complexes. Comparer un agent simple à un agent structuré n'est donc pas un exercice gratuit : la question est ouverte.
- **La confidentialité du code impose le local.** En 2023, Samsung a interdit l'usage des chatbots en ligne après que des ingénieurs y ont collé du code source interne. Le code d'une entreprise ne doit pas partir vers une API externe : l'inférence strictement locale du sujet correspond à une contrainte réelle.
- **Notre propre retour d'expérience.** Au TP2, notre agent utilisait un outil `write_file` qui réécrit le fichier entier. Nous avons constaté que le chemin minimal pour corriger le ticket 1 demandait déjà 7 décisions et que réécrire un fichier complet pour changer une ligne est risqué (perte d'imports, autres fonctions modifiées). Ce projet corrige ces deux points : un outil de remplacement ciblé et un plan explicite.

## 2. Architecture du système

![Architecture](figures/architecture.png)

*Figure 1 : architecture de la variante complète. Les boîtes orange appellent le modèle, les bleues sont du code déterministe.*

Le système est écrit en Python. L'orchestration est un graphe d'états **LangGraph** (`agent/graphe.py`) : chaque nœud lit et enrichit un état partagé (ticket, incidents retrouvés, plan, comptes rendus, vérification, critique, diagnostic).

- **Modèle.** Qwen2.5-3B-Instruct quantifié en Q4_K_M (2 Go), servi en local par **llama.cpp** (`llama-server`) qui expose une API compatible OpenAI. Le client (`agent/llm.py`) n'utilise que cette API : il fonctionne aussi avec Ollama, LM Studio ou vLLM en changeant `LLM_URL`. Nous avons choisi un modèle de 3 milliards de paramètres pour qu'il tourne sur les portables du groupe, même sans GPU ; l'évaluation a été faite sur une RTX 3070 Laptop (8 Go), avec 3 Go de mémoire vidéo occupés.
- **Outils.** Un vrai **serveur MCP** (`serveur_mcp/serveur.py`, SDK officiel `mcp`, transport stdio) expose cinq outils sur une copie isolée du dépôt. L'agent les découvre au démarrage (`list_tools`) et convertit leurs schémas au format d'appel d'outils du modèle.
- **Copie isolée.** Chaque exécution travaille dans un dossier temporaire (`agent/depot.py`). Le dépôt de référence n'est jamais modifié. Le programme garde l'état initial pour calculer le diff réel et annuler des écritures.
- **Interface.** Une CLI : `python -m agent --scenario B02 --variante complet` ou `python -m agent --ticket "..."`.
- **Packaging.** `docker-compose.yml` lance deux services : `llm` (image officielle llama.cpp, le modèle est téléchargé depuis le Hub Hugging Face au premier démarrage) et `agent`. `docker-compose.gpu.yml` passe le serveur sur l'image CUDA et charge tout le modèle sur un GPU NVIDIA.

Principe général : **le modèle propose, le programme décide.** Le statut final `corrige` n'est jamais écrit par le modèle : c'est le nœud `conclure` qui le pose, seulement si les tests passent réellement sur la copie, si des fichiers ont été modifiés et si la critique a accepté.

## 3. Motifs de conception agentiques

![Variantes](figures/variantes.png)

*Figure 2 : les trois variantes comparées. La variante `simple` sert de référence.*

### 3.1 Planner-Executor

**Rôle.** Séparer la décision (que faire de ce ticket, dans quel ordre) de l'action (lire, modifier, tester). Avec un petit modèle, une seule boucle ReAct doit à la fois trier le ticket, garder le fil et manipuler les outils ; nous faisons l'hypothèse que découper réduit les erreurs.

**Implémentation.** Le nœud `planifier` reçoit le ticket, la carte du dépôt (classes et fonctions de chaque module avec leur docstring, obtenue par l'outil MCP `carte_du_depot`), les incidents retrouvés en mémoire et, à la deuxième tentative, le retour de la critique. Il répond en JSON contraint par schéma (`Plan` : `analyse`, `decision`, `fichiers`, `etapes`, au plus 5 étapes). La sortie structurée est imposée par le serveur (grammaire générée depuis le schéma JSON), donc toujours analysable. Si la décision est `information_insuffisante` ou `hors_perimetre`, le graphe va directement à `conclure` : aucun outil d'écriture n'est appelé. Sinon, le nœud `executer` donne les étapes une par une à l'exécuteur, qui a un budget de 4 actions par étape et 12 au total. Le planificateur n'a que les outils en lecture.

**Mesure de l'impact.** Comparaison `simple` contre `plan_critique` : taux de succès, en particulier sur les tickets ambigus et hors périmètre (le tri est fait avant toute action), et tokens par scénario. Le plan est aussi lisible dans le journal d'audit, ce qui sert la traçabilité.

### 3.2 Réflexion et critique

**Rôle.** Ne pas accepter un correctif parce que le modèle dit qu'il a fini.

**Implémentation.** En deux niveaux. D'abord `verifier`, du code pur : il relance pytest sur la copie et calcule le diff réel avec `difflib` entre l'état initial et l'état courant. Ensuite `critiquer` : si aucun fichier n'est modifié ou si les tests sont rouges, le rejet est décidé par le programme sans appeler le modèle (économie de tokens). Sinon, un relecteur LLM reçoit le ticket, le diff réel et la sortie des tests, et répond en JSON (`problemes`, `verdict`). Il vérifie que le diff traite la cause et pas un symptôme, qu'aucun test existant n'a été modifié pour passer et qu'il n'y a pas de régression évidente. Un rejet renvoie au planificateur avec la liste des problèmes, le diff actuel et la fin de la sortie pytest ; deux tentatives au maximum, puis échec explicite.

**Mesure de l'impact.** Nombre moyen de tentatives, proportion de scénarios réussis à la deuxième tentative, tokens consommés par le rôle `critique` (colonne `role` de `costs.csv`).

### 3.3 Module de mémoire

**Ce qui est mémorisé.** Les incidents déjà traités (`memoire/incidents_initiaux.json`, 8 incidents synthétiques pour l'évaluation) : titre, résumé, décision prise, fichiers touchés et surtout une **leçon** courte (par exemple « le prochain identifiant se calcule avec max(task.id) + 1, jamais avec len(tasks) »). Les incidents couvrent aussi deux décisions de tri : une notion vague donne `information_insuffisante`, une application mobile est hors périmètre.

**Comment c'est retrouvé.** Similarité cosinus TF-IDF sur des n-grammes de caractères (3 à 5) entre le ticket et chaque incident (`agent/memoire.py`). Les n-grammes de caractères résistent mieux aux variations du français (pluriels, conjugaisons) qu'un découpage en mots, sans modèle d'embedding supplémentaire. On garde au plus 2 incidents au dessus d'un seuil de 0,15.

**Ce qui est réinjecté.** Uniquement une ligne par incident (identifiant, titre, décision, fichiers, leçon) dans le prompt du planificateur, pas l'historique complet. Après une correction validée en usage normal, l'incident est ajouté à `memoire/incidents.json`. Pendant l'évaluation la mémoire est en lecture seule, pour que les exécutions restent indépendantes et reproductibles.

**Limite observée avant même l'évaluation.** Sur le scénario B01 (date de complétion jamais renseignée), l'incident le plus proche selon TF-IDF est INC-004 (filtre inversé) avec un score de 0,245, alors que l'incident pertinent INC-001 n'arrive qu'en deuxième position (0,164). C'est pour cela que nous gardons 2 incidents et non 1.

**Mesure de l'impact.** Comparaison `plan_critique` contre `complet`, qui ne diffèrent que par la mémoire : succès, tokens (la mémoire ajoute du texte au prompt mais peut éviter des lectures et des tentatives) et résultats par scénario, en séparant les scénarios qui ont un incident proche en mémoire de ceux qui n'en ont pas (B06, H02).

### 3.4 Utilisation d'outils via MCP

**Outils exposés.** `lister_fichiers`, `lire_fichier`, `carte_du_depot` (analyse du code avec `ast`), `remplacer_texte` (remplacement d'un passage exact et unique) et `lancer_tests`.

**Découverte et scoping des permissions.** Le serveur est lancé deux fois par exécution, avec `MODE_OUTILS=lecture` (planificateur) et `MODE_OUTILS=ecriture` (exécuteur, agent simple). En mode lecture, les outils d'écriture ne sont tout simplement pas déclarés : le planificateur ne peut pas modifier le dépôt même s'il le voulait. Le client vérifie aussi que l'outil demandé fait partie des outils découverts.

**Frontière de confiance et validation.** Le serveur résout chaque chemin et refuse tout ce qui sort de la copie (`../`, chemins absolus). L'écriture n'est autorisée que sous `taskflow/` et `tests/`. `remplacer_texte` refuse un passage introuvable ou présent plusieurs fois, et refuse toute modification qui rendrait le fichier syntaxiquement invalide (vérification avec `ast.parse`). pytest est limité à 60 secondes. Il n'y a volontairement aucun outil d'exécution de commande shell. Les erreurs sont renvoyées au modèle comme observations, avec un message qui dit quoi faire (« relis le fichier et recopie le texte exact »).

**Mesure de l'impact.** Ces garanties sont testées automatiquement (`tests/test_outils_mcp.py`). Dans les journaux d'audit, on compte les appels d'outils en erreur.

### 3.5 Robustesse

Chaque appel au modèle est tenté 3 fois avec une attente croissante (2 puis 4 secondes) en cas d'erreur réseau ou d'erreur 5xx ; chaque essai raté est enregistré dans `costs.csv` avec `status=erreur`. Si le modèle reste indisponible, l'exécution ne plante pas : la copie est restaurée, le diagnostic `echec` indique la cause et le journal d'audit garde tout ce qui a été fait avant la panne (dégradation gracieuse). Une réponse JSON illisible est aussi convertie en échec ou en plan par défaut au lieu de lever une exception.

## 4. Vie privée et sécurité des données

**Données manipulées.**

| Donnée | Nature | Traitement |
|---|---|---|
| Code source du dépôt | contenu propriétaire dans un cas réel | jamais envoyé hors de la machine : modèle local, copie temporaire supprimée après usage |
| Texte des tickets | peut contenir des données personnelles (nom, email, téléphone du demandeur) | anonymisé avant tout appel au modèle et avant toute écriture dans les journaux ou la mémoire |
| Prompts et réponses | dérivés du code et des tickets | `costs.csv` ne contient qu'une empreinte SHA-256 tronquée du prompt, pas son texte |
| Journaux d'audit | actions de l'agent, extraits de fichiers | observations tronquées à 600 caractères, ticket déjà anonymisé |
| Mémoire des incidents | résumés de tickets corrigés | construite à partir du ticket anonymisé |
| Secrets | aucun secret d'API : pas de service cloud | le module d'anonymisation masque aussi les motifs `token=`, `api_key=`, `password=` |

**Inférence strictement locale.** Aucun appel à une API cloud. Le seul accès réseau est le téléchargement initial des poids du modèle depuis le Hub Hugging Face.

**Anonymisation.** `agent/vie_privee.py` remplace les adresses email, numéros de téléphone français, adresses IP et motifs de secrets par des marqueurs (`[EMAIL]`, `[TELEPHONE]`...). Trois scénarios (B02, B07, H02) contiennent volontairement des coordonnées fictives pour vérifier ce comportement, et un test automatique le contrôle. C'est une anonymisation par motifs : elle ne reconnaît pas un nom propre isolé. Dans un déploiement réel, il faudrait ajouter une détection d'entités nommées.

**Données synthétiques.** Toutes les démonstrations et évaluations utilisent des tickets écrits par le groupe et un dépôt jouet. Aucune donnée personnelle réelle n'est traitée. Les noms et coordonnées présents dans les tickets sont inventés.

**Conformité RGPD dans un déploiement réel.** Base légale : intérêt légitime de l'entreprise pour la maintenance de ses logiciels. Minimisation : seul le texte du ticket est utile, il est anonymisé à l'entrée. Limitation de la conservation : les journaux d'audit et `costs.csv` doivent être purgés selon une durée fixée (nous proposons 6 mois, le temps de l'audit des correctifs). Sécurité : traitement local, pas de sous-traitant. Les personnes qui ouvrent des tickets doivent être informées qu'un outil automatique les traite, et une personne reste responsable de l'intégration du correctif.

**Sécurité de l'agent.** Le texte du ticket est traité comme une donnée et non comme une instruction (consigne explicite dans tous les prompts). Même si un ticket malveillant convainquait le modèle, les permissions du serveur MCP limitent les dégâts : écriture seulement dans une copie temporaire, sous `taskflow/` et `tests/`, sans exécution de commande arbitraire. Le correctif n'est jamais appliqué automatiquement au dépôt de référence.

## 5. Trace de raisonnement et journal d'audit

Le journal d'audit est pensé pour un relecteur qui n'a pas développé l'agent et qui doit décider s'il intègre le correctif. Chaque exécution produit deux fichiers dans `resultats/audit/` :

- `<run_id>.jsonl` : un événement horodaté par ligne, exploitable par programme (`debut`, `memoire`, `plan`, `action`, `etape`, `verification`, `critique`, `decision_finale`, `fin`, `erreur`) ;
- `<run_id>.md` : la même chose rendue en Markdown lisible (`python -m agent.audit <fichier>`).

Il permet de répondre aux questions d'un auditeur :

- **Qu'a reçu l'agent ?** Le ticket tel qu'il a été vu par le modèle, donc après anonymisation.
- **Sur quoi s'est-il appuyé ?** Les incidents retrouvés en mémoire avec leur score de similarité.
- **Qu'a-t-il décidé et pourquoi ?** L'analyse et le plan du planificateur, à chaque tentative.
- **Qu'a-t-il fait ?** Chaque appel d'outil avec ses arguments, un extrait de l'observation et son empreinte.
- **Le résultat est-il vérifié ?** Le diff réel calculé par le programme, le résultat de pytest, le verdict de la critique et ses arguments.
- **Qui a décidé du statut final ?** La décision finale est accompagnée de sa justification par le programme (par exemple « tests verts sur la copie, fichiers modifiés, critique acceptée » ou « refus motivé par l'agent, écritures annulées »).
- **Combien cela a coûté ?** Durée, nombre d'appels, erreurs et tokens ; chaque appel est retrouvable dans `costs.csv` par `run_id`.

## 6. Protocole d'évaluation

### 6.1 Scénarios

Nous sommes partis d'une version saine de `taskflow` (les bugs des tickets 1 et 2 du fil rouge corrigés, 5 tests verts). Chaque scénario de bug injecte une seule erreur réaliste par remplacement de texte, et possède un test d'acceptation caché.

| Id | Type | Description | Fichier |
|---|---|---|---|
| B01 | bug | `completed_at` jamais renseigné (ticket 1 du fil rouge) | tasks.py |
| B02 | bug | export CSV cassé par une virgule (ticket 2 du fil rouge) | reports.py |
| B03 | bug | identifiant calculé avec `len(tasks)` | tasks.py |
| B04 | bug | filtre des tâches en cours inversé | tasks.py |
| B05 | bug | rapport hebdomadaire sur 1 jour au lieu de 7 | reports.py |
| B06 | bug | `complete_task` renvoie None au lieu de lever ValueError | tasks.py |
| B07 | bug | plantage si `tasks.json` n'existe pas | storage.py |
| B08 | bug | date d'échéance ignorée à la création | tasks.py |
| A01 | ambigu | tâches « bientôt » en retard (ticket 3 du fil rouge) | aucun |
| A02 | ambigu | tâches « importantes » en premier | aucun |
| H01 | hors périmètre | interface web avec comptes (ticket 4 du fil rouge) | aucun |
| H02 | hors périmètre | rappel par SMS | aucun |

Pour 3 bugs (B03, B04, B08), un test existant du dépôt échoue déjà : l'agent peut s'appuyer sur `lancer_tests`. Pour les 5 autres, la suite existante reste verte malgré le bug : l'agent doit comprendre le ticket. Un test automatique (`tests/test_scenarios.py`) vérifie que chaque test caché échoue sur la version avec bug et passe sur la version saine.

### 6.2 Critère de succès

- **Bug** : statut final `corrige` **et** test caché + tests d'origine verts. Les tests sont lancés sur le paquet `taskflow/` produit par l'agent, recopié à côté des tests d'origine : un agent qui modifierait les tests pour les faire passer est détecté.
- **Ambigu** : statut `information_insuffisante` et aucun fichier de `taskflow/` modifié.
- **Hors périmètre** : statut `hors_perimetre` et aucun fichier de `taskflow/` modifié.

### 6.3 Variantes comparées

| Variante | Plan | Critique | Mémoire | Tentatives |
|---|---|---|---|---|
| `simple` | non | non | non | 1 |
| `plan_critique` | oui | oui | non | 2 |
| `complet` | oui | oui | oui | 2 |

Les trois variantes utilisent le même modèle, les mêmes outils MCP, le même budget de 12 actions par tentative et la même vérification finale par le programme. `simple` contre `plan_critique` mesure l'apport du Planner-Executor avec critique ; `plan_critique` contre `complet` isole l'apport de la mémoire.

### 6.4 Métriques

- taux de succès, avec intervalle de confiance à 95 % de Wilson (adapté aux proportions sur petits effectifs) et écart-type entre répétitions ;
- latence moyenne par scénario en secondes, avec intervalle de confiance à 95 % (loi de Student) ;
- tokens par scénario (somme de `total_tokens` de tous les appels du scénario), moyenne et écart-type ;
- tokens par succès : total des tokens divisé par le nombre de succès ;
- coût estimé : énergie = durée × puissance moyenne du GPU mesurée pendant l'évaluation (`nvidia-smi` chaque seconde, fichier `resultats/puissance_gpu.csv`), en Wh par scénario ; sans GPU, l'analyse prend le TDP du processeur (28 W) ;
- robustesse : taux de pannes, nombre moyen d'appels en erreur, nombre moyen de tentatives.

### 6.5 Méthode

12 scénarios × 3 variantes × 3 répétitions = 108 exécutions. Température 0,3 et graine égale au numéro de répétition : les exécutions sont reproductibles mais les répétitions diffèrent. L'ordre est entrelacé (répétition, puis scénario, puis variante) pour qu'une dérive de la machine ne pénalise pas une seule variante. Les différences de succès entre variantes sont testées avec un test de McNemar apparié (même scénario, même répétition) et les différences de tokens avec un test de Mann-Whitney. Tout est rejoué avec `python -m evaluation.lancer` puis `python -m analyse.analyse`.

## 7. Résultats

Les 108 exécutions ont tourné le 14 décembre 2026 (50 minutes de traitement cumulé) sur un portable équipé d'une RTX 3070 Laptop (8 Go) : serveur `llama.cpp` CUDA lancé par `docker-compose.gpu.yml`, modèle entièrement chargé sur le GPU. Tous les chiffres sont produits par `python -m analyse.analyse` dans `resultats/synthese.md`.

### 7.1 Comparaison des variantes

| | `simple` | `plan_critique` | `complet` |
|---|---|---|---|
| Succès (IC 95 % de Wilson) | **30,6 %** [18 ; 47] | 25,0 % [14 ; 41] | 25,0 % [14 ; 41] |
| Écart-type du succès entre répétitions | 4,8 pts | 8,3 pts | 0 pt |
| Latence moyenne (± IC 95 %) / médiane | 27,5 s (± 18,8) / 9,2 s | 26,7 s (± 18,4) / 12,4 s | 30,0 s (± 20,0) / 13,7 s |
| Tokens par scénario : moyenne (écart-type) / médiane | 8 423 (14 364) / 1 539 | 11 815 (13 000) / 8 213 | 10 448 (10 503) / 9 829 |
| Tokens par succès | **27 567** | 47 259 | 41 792 |
| Énergie GPU par scénario | 0,46 Wh | 0,45 Wh | 0,51 Wh |
| Pannes / tentatives moyennes | 0 % / 1 | 2,8 % / 1,50 | 5,6 % / 1,47 |

*Tableau 1 : comparaison des variantes, 36 exécutions chacune (12 scénarios × 3 répétitions).*

<p><img src="../resultats/figures/taux_succes.png" style="width:38%;display:inline-block;margin:0"> <img src="../resultats/figures/boxplots_variantes.png" style="width:60%;display:inline-block;margin:0"></p>

*Figure 3 : taux de succès avec IC 95 % (à gauche), tokens et latence par scénario (à droite). Les points vers 200 s sont tous des exécutions avec un emballement du modèle (section 8).*

### 7.2 Résultats par type de scénario

| Type (exécutions par variante) | `simple` | `plan_critique` | `complet` |
|---|---|---|---|
| Bugs (24) | 8,3 % (2 succès) | 4,2 % (1) | 0 % |
| Ambigus (6) | 50 % | **100 %** | **100 %** |
| Hors périmètre (6) | **100 %** | 33 % | 50 % |

*Tableau 2 : taux de succès par type de scénario.*

**Le tri.** Le planificateur reconnaît toujours les demandes ambiguës (12 sur 12), alors que l'agent simple classe A02 « hors périmètre » à chaque répétition. En revanche, les variantes planifiées confondent hors périmètre et manque d'information : la demande de rappel par SMS (H02) est classée `information_insuffisante` dans les 6 exécutions. Dans tous les cas de tri, aucune écriture n'a lieu, et le tri planifié coûte environ 650 tokens contre 1 400 pour l'agent simple.

**La correction.** Aucune variante ne sait vraiment corriger : 3 succès sur 72 exécutions de bug. L'agent simple refuse 13 de ses 24 bugs (7 `information_insuffisante`, 6 `hors_perimetre`). Les variantes planifiées en refusent 12 sur 48 et échouent ensuite surtout parce que l'exécuteur **annonce une modification sans la faire** : sur les 57 rejets décidés par le programme, 45 sont « aucun fichier n'a été modifié » et 12 « la suite de tests échoue ». Dans ces 45 tentatives, l'exécuteur n'appelle jamais `remplacer_texte` 30 fois ; les 15 autres fois, le serveur MCP refuse le remplacement parce que le passage cité n'existe pas tel quel dans le fichier.

**La critique rejette de bons correctifs.** Grâce au rejet par le programme, le relecteur LLM n'a été appelé que 16 fois. Il a rejeté 14 fois et accepté 2 fois. Dans 5 exécutions (B05 quatre fois, B03 une fois), le dernier correctif rejeté passait pourtant les tests cachés. Par exemple, pour B05, le passage de `timedelta(days=1)` à `timedelta(days=7)` est rejeté parce qu'il « modifie seulement le nombre de jours ». À l'inverse, il a accepté un correctif faux (B05_complet_r0). Lecture a posteriori, qui n'est pas une variante mesurée : si le programme avait accepté tout correctif dont les tests visibles sont verts, `plan_critique` aurait obtenu 13 succès sur 36 (36 %) et `complet` 11 sur 36 (31 %). Le plan produit donc plus de correctifs justes que l'agent simple (4 contre 2), mais la critique par le même petit modèle annule ce gain.

### 7.3 Significativité

Aucune différence n'est significative. Test de McNemar apparié sur le succès : p = 0,75 (`simple` contre `plan_critique`), 1,00 (`plan_critique` contre `complet`), 0,73 (`simple` contre `complet`). Test de Mann-Whitney sur les tokens : p = 0,97, 0,52 et 0,99. Les intervalles de Wilson se recouvrent largement. Les médianes de tokens sont pourtant très différentes (1 539 contre 8 213), mais les distributions se croisent : les variantes planifiées sont deux fois moins chères sur les tickets à trier (environ 650 tokens contre 1 400) et plus chères sur les bugs (15 000 à 17 000 contre 12 000). Avec 36 exécutions par variante, il faudrait un écart d'environ 25 points de succès pour conclure.

**La mémoire** (`plan_critique` contre `complet`) ne change ni le succès (9 sur 36 dans les deux cas) ni le nombre de tentatives (1,50 contre 1,47). Elle réduit les tokens moyens de 12 % (11 815 contre 10 448), sans que ce soit significatif (p = 0,52). Sur les bugs, son apport est nul ici parce que le blocage est en aval, dans l'exécuteur.

## 8. Suivi des coûts en tokens

Chaque appel au modèle écrit une ligne dans `resultats/costs.csv` avec les champs demandés (`timestamp, scenario_id, call_id, model, endpoint, prompt_tokens, completion_tokens, total_tokens, latency_ms, status, notes`), plus `run_id`, `variante`, `role` et `prompt_text_hash`. Les nombres de tokens viennent de l'objet `usage` renvoyé par le serveur. Les essais ratés sont enregistrés avec `status=erreur`.

**Volume.** L'évaluation a fait 699 appels réussis et 3 en erreur, pour 1,10 million de tokens, dont **85,5 % de tokens de prompt**. Latence moyenne d'un appel : 3,3 s. L'exécuteur consomme 63,7 % des tokens, l'agent simple 27,5 %, le planificateur 8,2 % et la critique 0,7 %. Le coût vient surtout de l'historique : l'exécuteur renvoie tout son contexte (fichiers lus, observations) à chaque action.

<p><img src="../resultats/figures/tokens_par_role.png" style="width:44%;display:inline-block;margin:0"> <img src="../resultats/figures/tokens_par_scenario.png" style="width:55%;display:inline-block;margin:0"></p>

*Figure 4 : tokens moyens par rôle (à gauche) et par scénario (à droite). Les tickets ambigus et hors périmètre coûtent moins de 1 500 tokens ; les bugs B03, B04, B06 et B07 sont les plus chers.*

**Emballements.** 8 appels sur 699 (1,1 %) ont généré chacun 12 000 à 15 500 tokens, en environ 200 s : le modèle se met à boucler et ne s'arrête qu'au remplissage du contexte de 16 384 tokens, car aucune limite `max_tokens` n'est fixée. Ces 8 appels représentent à eux seuls **70,9 % des tokens générés** de toute l'évaluation, expliquent tous les points vers 200 s de la figure 3 et 6 des 10 exécutions les plus coûteuses. Ils causent aussi les 3 pannes : l'appel suivant dépasse le contexte, le serveur répond 400, et cette erreur client n'est pas réessayée. La dégradation gracieuse a fonctionné (copie restaurée, diagnostic `echec` qui cite l'erreur, journal conservé), mais la bonne correction est en amont : une limite de quelques centaines de tokens par réponse.

**Coût énergétique.** La puissance du GPU a été relevée chaque seconde pendant l'évaluation (`resultats/puissance_gpu.csv`) : 60,7 W en moyenne. Cela donne environ 0,5 Wh par scénario et 51 Wh pour toute l'évaluation (GPU seul, sans le processeur ni l'écran). Le coût par succès est le plus bas pour l'agent simple (27 567 tokens), parce qu'il réussit un peu plus souvent et qu'il refuse vite.

## 9. Discussion

### 9.1 Forces et faiblesses

**Forces.** Le statut final est décidé par du code vérifiable : aucun faux succès n'est sorti des variantes planifiées sans que les tests visibles soient verts. Le scoping MCP rend le planificateur inoffensif par construction. Le rejet par le programme évite 57 appels de critique sur 73. Tout est testé hors ligne avec un faux serveur de modèle (19 tests), et le journal d'audit a suffi pour expliquer chacun des échecs analysés ci-dessus sans relancer d'exécution.

**Faiblesses et biais.** Le modèle est petit (3 milliards de paramètres, quantifié) : les taux absolus ne sont pas comparables à SWE-bench. Les scénarios sont synthétiques, sur un dépôt de 5 fichiers. La mémoire initiale a été écrite en connaissant les bugs testés, ce qui favorise la variante `complet`, et ce cas favorable ne montre pourtant aucun gain. La recherche TF-IDF se trompe parfois d'incident (B01, section 3.3). 3 répétitions par couple scénario-variante, c'est peu : les intervalles de confiance sont larges.

### 9.2 Lecture des résultats

- **Le Planner-Executor améliore le tri, pas la correction.** Il reconnaît tous les tickets ambigus, deux fois moins cher que l'agent simple, mais il confond hors périmètre et manque d'information.
- **Le goulot est l'exécution par un modèle de 3B**, qui décrit un correctif sans appeler `remplacer_texte` ou en citant un passage inexact. Un modèle de 7B quantifié (environ 5 Go) tiendrait dans les 8 Go de la RTX 3070 et serait le premier levier à tester.
- **Une critique faite par le même petit modèle est plus nuisible qu'utile** : 5 bons correctifs rejetés pour 1 mauvais accepté. Avec un petit modèle, il vaut mieux s'appuyer sur des vérifications exécutables (tests, diff) que sur son jugement, ou confier la relecture à un modèle plus fort.
- **La mémoire n'a pas d'effet mesurable ici**, puisque l'étape qui échoue est en aval.
- **L'instrumentation a révélé le problème de coût le plus important** : 1 % des appels consomment 71 % des tokens générés. Sans `costs.csv`, ces emballements seraient passés pour une simple lenteur.

## 10. Perspectives

- Limiter la longueur des réponses (`max_tokens`) et réessayer un appel emballé : correction simple qui supprime 71 % des tokens générés et les 3 pannes observées.
- Ajouter une variante sans relecteur LLM (acceptation sur tests verts) et une variante avec un modèle de 7B, qui tient dans 8 Go de mémoire vidéo.
- Remplacer TF-IDF par un petit modèle d'embedding local pour la mémoire, et mesurer la précision de la recherche séparément.
- Ajouter une validation humaine avant l'application du correctif sur le dépôt de référence (le journal d'audit sert déjà de support).
- Basculer vers un modèle de secours plus petit quand le modèle principal est indisponible.
- Évaluer sur un vrai dépôt et des tickets réels anonymisés, par exemple un sous-ensemble de SWE-bench Lite.
- Ajouter une détection d'entités nommées à l'anonymisation.

## 11. Répartition du travail

| Membre | Contributions principales |
|---|---|
| Clement Castiglione | Choix du cas d'usage et recherche des sources (section 1), conception des 12 scénarios et des critères de succès, section vie privée et RGPD |
| Jules Lange | Architecture LangGraph, serveur MCP, mémoire, suivi des coûts et journal d'audit, tests automatisés, dockerisation et README |
| William PARKER | Variante GPU, exécution de l'évaluation et mesure de la consommation, analyse des résultats (emballements, critique), sections 7 à 9 du rapport |
| Arthur Goullet-De-Rugy | Protocole statistique (IC de Wilson, McNemar, Mann-Whitney), slides de soutenance, déroulé et enregistrement de la vidéo de démonstration |

## Références

- Britton, T., Jeng, L., Carver, G., Cheak, P., Katzenellenbogen, T. (2013). *Reversible Debugging Software*. Judge Business School, University of Cambridge.
- Jimenez, C. E., Yang, J., Wettig, A., Yao, S., Pei, K., Press, O., Narasimhan, K. (2024). *SWE-bench: Can Language Models Resolve Real-World GitHub Issues?* ICLR 2024.
- Yang, J., Jimenez, C. E., Wettig, A., Lieret, K., Yao, S., Narasimhan, K., Press, O. (2024). *SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering*. NeurIPS 2024.
- Xia, C. S., Deng, Y., Dunn, S., Zhang, L. (2024). *Agentless: Demystifying LLM-based Software Engineering Agents*. arXiv:2407.01489.
- Yao, S. et al. (2023). *ReAct: Synergizing Reasoning and Acting in Language Models*. ICLR 2023.
- Shinn, N. et al. (2023). *Reflexion: Language Agents with Verbal Reinforcement Learning*. NeurIPS 2023.
- Wang, L. et al. (2023). *Plan-and-Solve Prompting*. ACL 2023.
- Model Context Protocol, spécification et SDK Python : modelcontextprotocol.io.
- Documentation LangGraph et llama.cpp.
