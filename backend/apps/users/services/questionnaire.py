"""Risk questionnaire and the deterministic mapping answers → optimiser parameters.

The mapping is the contract shown to the user on the "Risk profile" screen ("How the
profile affects optimisation"); keep the two in sync. Labels are English msgids
translated via gettext.
"""

from dataclasses import dataclass

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

QUESTIONNAIRE: list[dict] = [
    {
        "key": "experience",
        "question": gettext_lazy("What is your investing experience?"),
        "options": [
            {"value": "none", "label": gettext_lazy("Never invested yet"), "points": 0},
            {
                "value": "basic",
                "label": gettext_lazy("Deposits, government bonds or a few stocks"),
                "points": 8,
            },
            {
                "value": "active",
                "label": gettext_lazy("I invest regularly in stocks or funds"),
                "points": 15,
            },
            {
                "value": "pro",
                "label": gettext_lazy("I work with the market professionally"),
                "points": 20,
            },
        ],
    },
    {
        "key": "goal",
        "question": gettext_lazy("What is the main goal of this portfolio?"),
        "options": [
            {
                "value": "preserve",
                "label": gettext_lazy("Protect capital from inflation"),
                "points": 0,
            },
            {"value": "income", "label": gettext_lazy("Regular income (dividends)"), "points": 5},
            {"value": "growth", "label": gettext_lazy("Capital growth"), "points": 12},
            {
                "value": "aggressive_growth",
                "label": gettext_lazy("Maximum growth, I accept the risk"),
                "points": 20,
            },
        ],
    },
    {
        "key": "horizon",
        "question": gettext_lazy("For how long are you investing?"),
        "options": [
            {"value": "1", "label": gettext_lazy("Up to 1 year"), "points": 0},
            {"value": "3", "label": gettext_lazy("1–3 years"), "points": 6},
            {"value": "7", "label": gettext_lazy("3–10 years"), "points": 14},
            {"value": "15", "label": gettext_lazy("Over 10 years"), "points": 20},
        ],
    },
    {
        "key": "drawdown",
        "question": gettext_lazy("The portfolio fell 20% in a month. What would you do?"),
        "options": [
            {
                "value": "sell_all",
                "label": gettext_lazy("Sell everything to avoid further losses"),
                "points": 0,
            },
            {"value": "sell_part", "label": gettext_lazy("Sell part of it"), "points": 6},
            {"value": "hold", "label": gettext_lazy("Hold, without buying more"), "points": 13},
            {
                "value": "buy_more",
                "label": gettext_lazy("Buy more — it is an opportunity"),
                "points": 20,
            },
        ],
    },
    {
        "key": "liquidity",
        "question": gettext_lazy("Might you need this money unexpectedly?"),
        "options": [
            {"value": "likely", "label": gettext_lazy("Yes, quite likely"), "points": 0},
            {"value": "maybe", "label": gettext_lazy("Maybe part of it"), "points": 8},
            {
                "value": "unlikely",
                "label": gettext_lazy("No, these are long-term funds"),
                "points": 20,
            },
        ],
    },
    {
        "key": "excluded_sectors",
        "question": gettext_lazy("Which sectors do you want to exclude? (optional)"),
        "multiple": True,
        "options": [
            {"value": "Tobacco", "label": gettext_lazy("Tobacco")},
            {"value": "Gambling", "label": gettext_lazy("Gambling")},
            {"value": "Energy", "label": gettext_lazy("Oil & gas")},
            {"value": "Defense", "label": gettext_lazy("Defense")},
            {"value": "Financial Services", "label": gettext_lazy("Financials")},
        ],
    },
    {
        "key": "max_position",
        "question": gettext_lazy("What is the maximum share one stock may take?"),
        "options": [
            {"value": "0.05", "label": "5%"},
            {"value": "0.10", "label": "10%"},
            {"value": "0.15", "label": "15%"},
            {"value": "0.25", "label": "25%"},
        ],
    },
]

_MAX_POINTS = 100  # five scored questions × 20


@dataclass(frozen=True, slots=True)
class ProfileParameters:
    score: int
    risk_tolerance: str
    goal: str
    horizon_years: int
    drawdown_reaction: str
    excluded_sectors: list[str]
    max_position_weight: float
    sigma_scale: float
    covariance_window_months: int
    rebalance_frequency: str

    @property
    def label(self) -> str:
        return {"low": _("conservative"), "moderate": _("moderate"), "high": _("aggressive")}[
            self.risk_tolerance
        ]


class ProfileMapper:
    """answers → ProfileParameters. Unknown/missing answers count as the most cautious option."""

    @staticmethod
    def validate(answers: dict) -> tuple[bool, str]:
        for question in QUESTIONNAIRE:
            key = question["key"]
            if key == "excluded_sectors":
                continue
            value = answers.get(key)
            if value is None:
                return False, _("No answer to the question “%(q)s”") % {"q": question["question"]}
            if str(value) not in {o["value"] for o in question["options"]}:
                return False, _("Invalid answer for “%(key)s”") % {"key": key}
        return True, ""

    @staticmethod
    def map(answers: dict) -> ProfileParameters:
        points = 0
        for question in QUESTIONNAIRE:
            if "points" not in question["options"][0]:
                continue
            chosen = str(answers.get(question["key"], question["options"][0]["value"]))
            option = next(
                (o for o in question["options"] if o["value"] == chosen), question["options"][0]
            )
            points += option["points"]
        score = round(points / _MAX_POINTS * 100)
        risk = "low" if score < 35 else "moderate" if score < 70 else "high"
        horizon = int(answers.get("horizon", 3))
        max_position = float(
            answers.get("max_position", {"low": 0.10, "moderate": 0.15, "high": 0.25}[risk])
        )
        # A cautious investor trusts model views less: larger sigma → smaller tilt.
        sigma_scale = {"low": 1.5, "moderate": 1.0, "high": 0.7}[risk]
        window = 12 if horizon <= 1 else 36 if horizon <= 7 else 60
        cadence = "monthly" if horizon <= 1 else "quarterly"
        return ProfileParameters(
            score=score,
            risk_tolerance=risk,
            goal=str(answers.get("goal", "growth")),
            horizon_years=horizon,
            drawdown_reaction=str(answers.get("drawdown", "hold")),
            excluded_sectors=[str(s) for s in answers.get("excluded_sectors") or []],
            max_position_weight=max_position,
            sigma_scale=sigma_scale,
            covariance_window_months=window,
            rebalance_frequency=cadence,
        )

    @staticmethod
    def explain(params: ProfileParameters) -> list[dict[str, str]]:
        """Rows for "How the profile affects optimization"."""
        cadence = _("monthly") if params.rebalance_frequency == "monthly" else _("quarterly")
        return [
            {
                "field": _("Risk tolerance"),
                "value": params.label,
                "effect": _("position cap ≤ %(cap).0f%% · trust in views σ ×%(scale).1f")
                % {"cap": params.max_position_weight * 100, "scale": params.sigma_scale},
            },
            {
                "field": _("Horizon"),
                "value": _("%(years)d y.") % {"years": params.horizon_years},
                "effect": _("covariance window %(months)d months · rebalancing %(cadence)s")
                % {"months": params.covariance_window_months, "cadence": cadence},
            },
            {
                "field": _("Excluded sectors"),
                "value": ", ".join(params.excluded_sectors) or _("none"),
                "effect": _("hard constraints: weight = 0"),
            },
            {
                "field": _("Reaction to a −20% drawdown"),
                "value": _(params.drawdown_reaction.replace("_", " ")),
                "effect": _("stress test + alert when a cap is breached"),
            },
        ]
