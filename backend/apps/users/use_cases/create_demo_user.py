"""Demo login: a throw-away user with a moderate profile and a seeded demo portfolio."""

import secrets

from django.db import transaction

from apps.portfolios.services import DemoPortfolioService
from apps.users.models import User
from apps.users.services import ProfileService
from apps.users.use_cases.register_user import RegisterUserOutput, issue_tokens

DEMO_ANSWERS = {
    "experience": "basic",
    "goal": "growth",
    "horizon": "7",
    "drawdown": "hold",
    "liquidity": "unlikely",
    "excluded_sectors": ["Tobacco", "Gambling"],
    "max_position": "0.15",
}


class CreateDemoUserUseCase:
    @transaction.atomic
    def execute(self) -> RegisterUserOutput:
        token = secrets.token_hex(4)
        user = User.objects.create_user(
            email=f"demo-{token}@finradar.local",
            password=secrets.token_urlsafe(16),
            display_name="Demo Investor",
            is_demo=True,
        )
        profile = ProfileService().create_version(user, DEMO_ANSWERS)
        DemoPortfolioService().create_for(user, profile)
        access, refresh = issue_tokens(user)
        return RegisterUserOutput(success=True, user=user, access=access, refresh=refresh)
