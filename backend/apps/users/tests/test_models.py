import pytest

from apps.users.models import User


@pytest.mark.django_db
def test_create_user_uses_email_as_login():
    user = User.objects.create_user(email="Investor@Example.com", password="secret123")
    assert user.email == "Investor@example.com"
    assert user.check_password("secret123")
    assert user.is_demo is False


@pytest.mark.django_db
def test_initials_from_display_name():
    user = User.objects.create_user(email="a@b.c", password="x", display_name="Олексій Іванов")
    assert user.initials == "ОІ"
