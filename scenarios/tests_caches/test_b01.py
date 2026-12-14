from datetime import datetime

from taskflow.reports import weekly_summary
from taskflow.tasks import add_task, complete_task


def test_completed_at_renseigne():
    tasks = []
    add_task(tasks, "A faire")
    task = complete_task(tasks, 1)
    assert task.completed_at is not None
    datetime.fromisoformat(task.completed_at)


def test_rapport_compte_les_taches_terminees():
    tasks = []
    add_task(tasks, "A faire")
    complete_task(tasks, 1)
    assert weekly_summary(tasks)["completed"] == 1
