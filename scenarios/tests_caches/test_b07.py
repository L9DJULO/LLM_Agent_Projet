from taskflow.storage import load_tasks, save_tasks
from taskflow.tasks import add_task


def test_fichier_absent(tmp_path):
    assert load_tasks(str(tmp_path / "absent.json")) == []


def test_aller_retour(tmp_path):
    tasks = []
    add_task(tasks, "Persistante")
    chemin = str(tmp_path / "tasks.json")
    save_tasks(chemin, tasks)
    assert load_tasks(chemin)[0].title == "Persistante"
