import pytest
from django.urls import reverse

from apps.research.models import InteractionEvent
from apps.users.models import User

pytestmark = pytest.mark.django_db


def test_events_are_discarded_without_consent(api_client):
    user = User.objects.create_user(email="a@example.com", password="secret123")
    api_client.force_authenticate(user)
    r = api_client.post(
        reverse("research:events"), {"events": [{"action": "proposal.computed"}]}, format="json"
    )
    assert r.status_code == 202 and r.data == {"stored": 0, "consent": False}
    assert InteractionEvent.objects.count() == 0


def test_events_are_stored_pseudonymously_with_consent(api_client):
    user = User.objects.create_user(
        email="a@example.com", password="secret123", research_consent=True
    )
    api_client.force_authenticate(user)
    r = api_client.post(
        reverse("research:events"),
        {
            "events": [
                {
                    "action": "evidence.opened",
                    "payload": {"view_id": "x", "email": "leak@x.y"},
                    "condition_id": "A",
                }
            ]
        },
        format="json",
    )
    assert r.data["stored"] == 1
    event = InteractionEvent.objects.get()
    assert (
        event.research_id != str(user.id)
        and "email" not in event.payload
        and event.payload["view_id"] == "x"
    )
    assert event.condition_id == "A"
