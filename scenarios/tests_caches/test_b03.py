from taskflow.tasks import Task, add_task


def test_identifiants_uniques():
    tasks = []
    t1 = add_task(tasks, "Une")
    t2 = add_task(tasks, "Deux")
    assert t1.id != t2.id


def test_identifiant_apres_suppression():
    tasks = [Task(id=1, title="a", created_at="2026-12-01T10:00:00"),
             Task(id=5, title="b", created_at="2026-12-01T10:00:00")]
    assert add_task(tasks, "c").id == 6
