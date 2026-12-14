import csv

from taskflow.reports import export_csv
from taskflow.tasks import add_task


def test_titre_avec_virgule(tmp_path):
    tasks = []
    add_task(tasks, "Courses, menage", due_date="2026-12-01")
    chemin = tmp_path / "export.csv"
    export_csv(tasks, str(chemin))
    with open(chemin, encoding="utf-8", newline="") as f:
        lignes = list(csv.reader(f))
    assert lignes[0] == ["id", "title", "due_date", "completed"]
    assert lignes[1] == ["1", "Courses, menage", "2026-12-01", "False"]
