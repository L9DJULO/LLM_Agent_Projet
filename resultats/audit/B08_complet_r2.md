# Journal d'audit B08_complet_r2

**Variante** : complet  
**Modele** : qwen2.5-3b-instruct  
**Scenario** : B08  

## Ticket (anonymise)

```
La date d'echeance n'est jamais enregistree
Quand j'ajoute une tache avec --due 2026-12-01, la date d'echeance est perdue : la colonne due_date de l'export CSV est toujours vide.
```

## Memoire (14:02:21)
Aucun incident similaire au dessus du seuil.

- Action 1 [planificateur] `carte_du_depot` {}
  - observation : taskflow/__init__.py
taskflow/cli.py
  def build_parser : 
  def main : 
taskflow/reports.py
  def weekly_summary : Retourne un resume des taches creees/terminees sur les 7 derniers jours.
  def export_csv : Exporte les taches au format CSV (id,title,due_date,completed).
taskflow/storage.py
  def lo [...]
## Plan, tentative 1 (14:02:22)

Decision : **information_insuffisante**

Analyse : information_insuffisante


## Decision finale (14:02:22)

```json
{
  "statut": "information_insuffisante",
  "cause_probable": "information_insuffisante",
  "correctif_propose": "",
  "fichiers_concernes": []
}
```
Justification : refus motive par l'agent

## Bilan

- statut : information_insuffisante
- duree : 5.1 s
- appels modele : 1 (erreurs : 0)
- tokens : 651
