from dataclasses import dataclass

from django.db import transaction
from django.utils.translation import gettext as _
from rest_framework_simplejwt.tokens import RefreshToken

from apps.users.models import User


@dataclass(frozen=True, slots=True)
class RegisterUserInput:
    email: str
    password: str
    display_name: str = ""


@dataclass(frozen=True, slots=True)
class RegisterUserOutput:
    success: bool
    user: User | None = None
    access: str = ""
    refresh: str = ""
    error: str = ""


def issue_tokens(user: User) -> tuple[str, str]:
    refresh = RefreshToken.for_user(user)
    return str(refresh.access_token), str(refresh)


class RegisterUserUseCase:
    @transaction.atomic
    def execute(self, data: RegisterUserInput) -> RegisterUserOutput:
        if User.objects.filter(email__iexact=data.email).exists():
            return RegisterUserOutput(
                success=False, error=_("A user with this email already exists.")
            )
        user = User.objects.create_user(
            email=data.email, password=data.password, display_name=data.display_name
        )
        access, refresh = issue_tokens(user)
        return RegisterUserOutput(success=True, user=user, access=access, refresh=refresh)
