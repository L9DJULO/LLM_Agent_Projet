# Journal d'audit B06_simple_r0

**Variante** : simple  
**Modele** : qwen2.5-3b-instruct  
**Scenario** : B06  

## Ticket (anonymise)

```
complete sur un id inexistant ne signale rien
Quand j'appelle complete_task avec un id qui n'existe pas, la fonction renvoie None sans erreur et la CLI plante plus loin avec AttributeError: 'NoneType' object has no attribute 'id'. Une erreur claire (ValueError) devrait etre levee par complete_task.
```

- Action 1 [agent] `lire_fichier` {"chemin": "taskflow/tasks.py"}
  - observation : """Modele de tache et operations de base."""
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import List, Optional


@dataclass
class Task:
    id: int
    title: str
    created_at: str
    due_date: Optional[str] = None
    completed: bool = False
    completed_ [...]
- Action 2 [agent] `remplacer_texte` {"chemin": "taskflow/tasks.py", "ancien": "return None", "nouveau": "raise ValueError('Task id not found')"}
  - observation : OK : taskflow/tasks.py modifie
- Action 3 [agent] `lancer_tests` {}
  - observation : SUCCES
.....                                                                    [100%]
5 passed in 0.03s


## Verification par le programme (13:20:43)

Tests : **verts**  
Fichiers modifies : ['taskflow/tasks.py']

```diff
--- a/taskflow/tasks.py
+++ b/taskflow/tasks.py
@@ -46,7 +46,7 @@
             task.completed = True
             task.completed_at = datetime.now().isoformat(timespec="seconds")
             return task
-    return None
+    raise ValueError('Task id not found')
 
 
 def list_tasks(tasks: List[Task], only_pending: bool = False) -> List[Task]:

```

## Decision finale (13:20:43)

```json
{
  "statut": "corrige",
  "cause_probable": "La fonction 'complete_task' ne levait pas une ValueError pour un task_id inexistant. Elle renvoie None sans lever d'erreur. La modification a été apportée pour qu'elle lève une ValueError avec un message clair.",
  "correctif_propose": "La fonction 'complete_task' a été modifiée pour lève une ValueError si le task_id n'est pas trouvé.",
  "fichiers_concernes": [
    "taskflow/tasks.py"
  ]
}
```
Justification : tests verts sur la copie, fichiers modifies

## Bilan

- statut : corrige
- duree : 13.1 s
- appels modele : 5 (erreurs : 0)
- tokens : 6773
