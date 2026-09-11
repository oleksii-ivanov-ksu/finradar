import pytest
from django.urls import reverse
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_endpoint_reports_status():
    response = APIClient().get(reverse("health"))
    assert response.status_code == 200
    assert response.data["status"] in {"ok", "degraded"}
    assert response.data["db"] is True


def test_ping_task_runs_eagerly():
    from core.tasks import ping

    assert ping.delay().get() == "pong"
