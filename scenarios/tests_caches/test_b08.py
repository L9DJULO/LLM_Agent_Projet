from taskflow.tasks import add_task


def test_date_echeance_conservee():
    tasks = []
    task = add_task(tasks, "Rendre le projet", due_date="2026-12-20")
    assert task.due_date == "2026-12-20"
    assert tasks[0].due_date == "2026-12-20"
