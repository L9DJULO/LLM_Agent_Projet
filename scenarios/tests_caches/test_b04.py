from taskflow.tasks import add_task, complete_task, list_tasks


def test_filtre_taches_en_cours():
    tasks = []
    add_task(tasks, "Faite")
    add_task(tasks, "En cours")
    add_task(tasks, "En cours aussi")
    complete_task(tasks, 1)
    assert [t.id for t in list_tasks(tasks, only_pending=True)] == [2, 3]
    assert len(list_tasks(tasks)) == 3
