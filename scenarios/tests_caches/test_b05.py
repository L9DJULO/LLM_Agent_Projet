from datetime import datetime, timedelta

from taskflow.reports import weekly_summary
from taskflow.tasks import Task


def date(jours):
    return (datetime.now() - timedelta(days=jours)).isoformat(timespec="seconds")


def test_fenetre_de_sept_jours():
    tasks = [Task(id=1, title="recente", created_at=date(3)),
             Task(id=2, title="ancienne", created_at=date(10)),
             Task(id=3, title="aujourd'hui", created_at=date(0))]
    assert weekly_summary(tasks)["created"] == 2
