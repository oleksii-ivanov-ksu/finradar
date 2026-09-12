"""Demo login: a throw-away user with a moderate profile and a seeded demo portfolio."""

import secrets

from django.db import transaction

from apps.portfolios.services import DemoPortfolioService
from apps.users.models import User
from apps.users.services import ProfileService
from apps.users.use_cases.register_user import RegisterUserOutput, issue_tokens

# A balanced demo investor (questionnaire v2): some experience, stable finances, a 5–10 y
# horizon, comfortable with a −15…+20 % year, tobacco excluded.
DEMO_ANSWERS = {
    "experience": "occasional",
    "instruments": ["deposits", "index_funds"],
    "lived_drawdown": "held",
    "quiz_diversification": "ten_stocks",
    "quiz_recovery": "100",
    "quiz_filing": "annual",
    "wealth_share": "10_25",
    "income_stability": "stable",
    "emergency_fund": "3_6m",
    "liquidity_need": "unlikely",
    "horizon": "7",
    "age_band": "30_45",
    "self_word": "balanced",
    "sure_vs_gamble": "unsure",
    "range_choice": "r3",
    "drawdown": "hold",
    "regret": "same",
    "comfort_check": "3",
    "loss_lottery": "200",
    "check_frequency": "weekly",
    "decision_style": "numbers",
    "bias_self": ["none"],
    "goal": "growth",
    "excluded_sectors": [],
    "excluded_industries": ["tobacco"],
    "excluded_tickers": [],
    "max_position": "0.15",
    "max_sector": "0.35",
    "min_cash": "0.05",
}


class CreateDemoUserUseCase:
    @transaction.atomic
    def execute(self, language: str = "en") -> RegisterUserOutput:
        token = secrets.token_hex(4)
        user = User.objects.create_user(
            email=f"demo-{token}@finradar.local",
            password=secrets.token_urlsafe(16),
            display_name="Demo Investor",
            is_demo=True,
        )
        profile = ProfileService().create_version(user, DEMO_ANSWERS)
        portfolio = DemoPortfolioService().create_for(user, profile)
        # Demo accounts cannot talk to Sofia; a few seeded chats show what she does.
        from apps.assistant.services.demo_chats import seed_demo_chats

        seed_demo_chats(user, portfolio, language)
        access, refresh = issue_tokens(user)
        return RegisterUserOutput(success=True, user=user, access=access, refresh=refresh)
