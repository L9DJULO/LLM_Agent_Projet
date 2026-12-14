import pytest

from taskflow.tasks import add_task, complete_task


def test_id_inexistant_leve_une_erreur():
    tasks = []
    add_task(tasks, "Seule")
    with pytest.raises(ValueError):
        complete_task(tasks, 42)


def test_id_existant_toujours_ok():
    tasks = []
    add_task(tasks, "Seule")
    assert complete_task(tasks, 1).completed is True
