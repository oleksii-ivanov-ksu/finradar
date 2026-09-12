"""Demo login: one shared, read-only demo account (``DEMO_ACCOUNT_EMAIL``) with a moderate
profile, a seeded portfolio and introductory Sofia chats. Every visitor signs into the same
account; its portfolio keeps living through ``portfolios.demo_deposit`` / ``demo_rebalance``."""

from django.conf import settings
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


class DemoLoginUseCase:
    """Return tokens for the shared demo account, creating it on first use."""

    @transaction.atomic
    def execute(self, language: str = "en") -> RegisterUserOutput:
        user = self.ensure_account(language)
        access, refresh = issue_tokens(user)
        return RegisterUserOutput(success=True, user=user, access=access, refresh=refresh)

    @staticmethod
    @transaction.atomic
    def ensure_account(language: str = "en") -> User:
        """The demo user with its profile, portfolio and seeded chats (idempotent)."""
        user = User.objects.filter(email__iexact=settings.DEMO_ACCOUNT_EMAIL).first()
        if user is None:
            user = User.objects.create_user(
                email=settings.DEMO_ACCOUNT_EMAIL, display_name="Demo Investor", is_demo=True
            )
            user.set_unusable_password()  # reachable only through the demo login
            user.save(update_fields=["password"])
        profile = user.profile_versions.order_by("-created_at").first()
        if profile is None:
            profile = ProfileService().create_version(user, DEMO_ANSWERS)
        portfolio = user.portfolios.order_by("created_at").first()
        if portfolio is None:
            portfolio = DemoPortfolioService().create_for(user, profile)
            # Demo accounts cannot talk to Sofia; seeded chats in both UI languages show
            # what she does.
            from apps.assistant.services.demo_chats import seed_demo_chats

            for lang in ("en", "uk") if language.lower().startswith("en") else ("uk", "en"):
                seed_demo_chats(user, portfolio, lang)
        return user
