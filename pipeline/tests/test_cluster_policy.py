from types import SimpleNamespace

from airflow_local_settings import task_policy

from tasks.alerts import alert_task_failure


def test_every_task_alerts_when_it_fails() -> None:
    task = SimpleNamespace(on_failure_callback=[])

    task_policy(task)

    assert task.on_failure_callback == [alert_task_failure]


def test_a_task_keeps_its_own_failure_callbacks() -> None:
    task = SimpleNamespace(on_failure_callback=[print])

    task_policy(task)

    assert task.on_failure_callback == [print, alert_task_failure]
