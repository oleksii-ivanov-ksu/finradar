from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.assistant.models import ChatSession
from apps.portfolios.models import Portfolio, ProposalVersion
from apps.portfolios.tests.factories import PortfolioFactory, UserFactory
from apps.research.models import InteractionEvent, research_id_for
from apps.users.models import InvestorProfileVersion, User
from apps.users.services import AccountDeletionService, ProfileService
from apps.users.tasks import purge_demo_accounts
from apps.users.use_cases.create_demo_user import DEMO_ANSWERS

pytestmark = pytest.mark.django_db


def _user_with_everything(**kwargs) -> User:
    user = UserFactory(**kwargs)
    profile = ProfileService().create_version(user, DEMO_ANSWERS)
    portfolio = PortfolioFactory(owner=user, profile_version=profile)
    # a proposal PROTECTs the profile version: plain user.delete() would raise
    ProposalVersion.objects.create(
        portfolio=portfolio, profile_version=profile, created_by=user, as_of=timezone.now().date()
    )
    ChatSession.objects.create(user=user, title="q")
    InteractionEvent.objects.create(research_id=research_id_for(user), action="view_opened")
    return user


def test_service_removes_user_and_every_linked_row():
    user = _user_with_everything()
    other = _user_with_everything()
    report = AccountDeletionService().delete(user)
    assert report.counts["portfolios"] == 1 and report.counts["proposals"] == 1
    assert report.counts["chat_sessions"] == 1 and report.counts["research_events"] == 1
    assert not User.objects.filter(pk=user.pk).exists()
    assert not Portfolio.objects.filter(owner_id=user.pk).exists()
    assert not InvestorProfileVersion.objects.filter(user_id=user.pk).exists()
    assert not InteractionEvent.objects.filter(research_id=research_id_for(user)).exists()
    # the other account is untouched
    assert Portfolio.objects.filter(owner=other).count() == 1


def test_keep_research_events():
    user = _user_with_everything()
    rid = research_id_for(user)
    AccountDeletionService().delete(user, keep_research_events=True)
    assert InteractionEvent.objects.filter(research_id=rid).count() == 1


def test_purge_demo_users_respects_age_and_demo_flag():
    old_demo = _user_with_everything(is_demo=True)
    User.objects.filter(pk=old_demo.pk).update(date_joined=timezone.now() - timedelta(days=10))
    fresh_demo = _user_with_everything(is_demo=True)
    real = _user_with_everything()
    User.objects.filter(pk=real.pk).update(date_joined=timezone.now() - timedelta(days=30))
    assert purge_demo_accounts(7) == 1
    assert not User.objects.filter(pk=old_demo.pk).exists()
    assert User.objects.filter(pk__in=[fresh_demo.pk, real.pk]).count() == 2


def test_command_dry_run_yes_and_superuser_guard():
    user = _user_with_everything(email="gone@example.com")
    admin = UserFactory(email="root@example.com", is_superuser=True, is_staff=True)
    out = StringIO()
    call_command("delete_user", "gone@example.com", "--dry-run", stdout=out)
    assert "dry run" in out.getvalue() and User.objects.filter(pk=user.pk).exists()
    with pytest.raises(CommandError, match="superusers"):
        call_command("delete_user", "root@example.com", "--yes")
    with pytest.raises(CommandError, match="no user"):
        call_command("delete_user", "nobody@example.com", "--yes")
    call_command("delete_user", "GONE@example.com", "--yes", stdout=StringIO())
    assert not User.objects.filter(pk=user.pk).exists()
    assert User.objects.filter(pk=admin.pk).exists()


def test_command_purges_demo_accounts():
    demo = _user_with_everything(is_demo=True)
    User.objects.filter(pk=demo.pk).update(date_joined=timezone.now() - timedelta(days=8))
    out = StringIO()
    call_command("delete_user", "--demo-older-than", "7", "--yes", stdout=out)
    assert "deleted 1 user(s)" in out.getvalue()
    assert not User.objects.filter(pk=demo.pk).exists()
