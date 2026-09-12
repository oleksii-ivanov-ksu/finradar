"""Risk questionnaire v2 and the deterministic mapping answers → profile → optimiser.

Design: ``docs/research/RISK_PROFILE_DESIGN.md`` §4–§6. Three sub-scores (knowledge,
capacity, tolerance) instead of one sum; the composite is bounded by capacity and lowered by
at most one band for low knowledge; five bands drive the optimiser defaults; explicit limit
answers override the defaults and are shown as «ваш вибір». Everything here is pure and
versioned (``QUESTIONNAIRE_VERSION``) so a stored profile can always be re-derived.

Labels are English msgids translated via gettext; the frontend renders codes.
"""

from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

QUESTIONNAIRE_VERSION = "2.0"

BANDS = ("defensive", "cautious", "balanced", "growth", "aggressive")
BAND_THRESHOLDS = (20, 40, 60, 80)  # composite ≥ threshold → next band
BAND_DEFAULTS: dict[str, dict[str, float]] = {
    # ``cash`` is the buffer a level keeps out of the market by default (the liquidity answer
    # can only raise it): a cautious person should not be fully invested in equities.
    "defensive": {"cap": 0.08, "sector": 0.25, "sigma": 1.5, "tilt": 0.0, "cash": 0.20},
    "cautious": {"cap": 0.10, "sector": 0.30, "sigma": 1.25, "tilt": 0.5, "cash": 0.10},
    "balanced": {"cap": 0.15, "sector": 0.35, "sigma": 1.0, "tilt": 1.0, "cash": 0.05},
    "growth": {"cap": 0.20, "sector": 0.40, "sigma": 0.85, "tilt": 1.0, "cash": 0.0},
    "aggressive": {"cap": 0.25, "sector": 0.50, "sigma": 0.7, "tilt": 1.0, "cash": 0.0},
}
BAND_TO_TOLERANCE = {
    "defensive": "low",
    "cautious": "low",
    "balanced": "moderate",
    "growth": "high",
    "aggressive": "high",
}
RANGES = {  # C3 «portfolio range» item: (floor %, ceiling %) of a typical year
    "r1": (-2.0, 6.0),
    "r2": (-8.0, 12.0),
    "r3": (-15.0, 20.0),
    "r4": (-25.0, 30.0),
    "r5": (-40.0, 45.0),
}
LOSS_AVERSION = {"100": 1.0, "150": 1.5, "200": 2.0, "300": 3.0, "never": None}
# Fallback reference band of the tool (rolling 12-month outcomes of the capped equal-weight
# universe) when the live distribution is unavailable; the service passes the real numbers.
REFERENCE_P50_PCT = 9.0
REFERENCE_P90_PCT = 28.0

# Curated value screens on FMP industries (options with no tracked company are hidden).
INDUSTRY_SCREENS: dict[str, list[str]] = {
    "tobacco": ["Tobacco"],
    "defense": ["Aerospace & Defense"],
    "oil_gas": [
        "Oil & Gas Exploration & Production",
        "Oil & Gas Integrated",
        "Oil & Gas Refining & Marketing",
        "Oil & Gas Midstream",
        "Oil & Gas Equipment & Services",
    ],
    "gambling": ["Gambling", "Resorts & Casinos"],
    "alcohol": [
        "Beverages - Alcoholic",
        "Beverages - Brewers",
        "Beverages - Wineries & Distilleries",
    ],
}


def _opt(value: str, label, points: int | None = None, **extra) -> dict[str, Any]:
    option: dict[str, Any] = {"value": value, "label": label}
    if points is not None:
        option["points"] = points
    option.update(extra)
    return option


# kind: single | multi | scale | amount | date | tickers. ``scale`` items score their numeric
# value directly. ``dynamic`` options are resolved by the view from the universe.
BLOCKS: list[dict[str, Any]] = [
    {
        "key": "knowledge",
        "title": gettext_lazy("Knowledge and experience"),
        "items": [
            {
                "key": "experience",
                "kind": "single",
                "question": gettext_lazy("What is your investing experience?"),
                "options": [
                    _opt("none", gettext_lazy("Never invested yet"), 0),
                    _opt("basic", gettext_lazy("Deposits or government bonds"), 1),
                    _opt("occasional", gettext_lazy("A few stocks or funds, occasionally"), 2),
                    _opt(
                        "regular",
                        gettext_lazy("I invest in stocks or funds regularly, over 2 years"),
                        3,
                    ),
                    _opt("pro", gettext_lazy("I work with the market professionally"), 4),
                ],
            },
            {
                "key": "instruments",
                "kind": "multi",
                "optional": True,
                "show_if": {"experience": ["basic", "occasional", "regular", "pro"]},
                "question": gettext_lazy("Which instruments have you used?"),
                "options": [
                    _opt("deposits", gettext_lazy("Deposits")),
                    _opt("bonds", gettext_lazy("Bonds")),
                    _opt("index_funds", gettext_lazy("Index funds / ETFs")),
                    _opt("stocks", gettext_lazy("Individual stocks")),
                    _opt("derivatives", gettext_lazy("Derivatives or crypto")),
                ],
                "score": "count",  # min(count, 3) knowledge points
            },
            {
                "key": "lived_drawdown",
                "kind": "single",
                "show_if": {"experience": ["occasional", "regular", "pro"]},
                "question": gettext_lazy(
                    "Have you lived through a 20%+ fall of your own portfolio?"
                ),
                "options": [
                    _opt("no", gettext_lazy("No"), 0),
                    _opt("sold_part", gettext_lazy("Yes — I sold part of it"), 1),
                    _opt("held", gettext_lazy("Yes — I held"), 2),
                    _opt("bought_more", gettext_lazy("Yes — I bought more"), 2),
                ],
            },
            {
                "key": "quiz_diversification",
                "kind": "single",
                "quiz": True,
                "question": gettext_lazy("Which portfolio is less risky?"),
                "options": [
                    _opt("one_stock", gettext_lazy("One stock I know well"), 0),
                    _opt("ten_stocks", gettext_lazy("Ten stocks from different sectors"), 2),
                    _opt("same", gettext_lazy("The same"), 0),
                ],
            },
            {
                "key": "quiz_recovery",
                "kind": "single",
                "quiz": True,
                "question": gettext_lazy(
                    "A stock fell by 50%. By how much must it rise to get back to where it was?"
                ),
                "options": [
                    _opt("50", "50%", 0),
                    _opt("100", "100%", 2),
                    _opt("200", "200%", 0),
                ],
            },
            {
                "key": "quiz_filing",
                "kind": "single",
                "quiz": True,
                "question": gettext_lazy("What is a 10-K?"),
                "options": [
                    _opt("quarterly", gettext_lazy("A quarterly report"), 0),
                    _opt("annual", gettext_lazy("A company's annual report filed with the SEC"), 1),
                    _opt("forecast", gettext_lazy("An analysts' forecast"), 0),
                ],
            },
        ],
    },
    {
        "key": "capacity",
        "title": gettext_lazy("Financial capacity"),
        "items": [
            {
                "key": "wealth_share",
                "kind": "single",
                "question": gettext_lazy("What share of your savings will this portfolio be?"),
                "options": [
                    _opt("over_50", gettext_lazy("More than 50%"), 0),
                    _opt("25_50", gettext_lazy("25–50%"), 2),
                    _opt("10_25", gettext_lazy("10–25%"), 4),
                    _opt("under_10", gettext_lazy("Less than 10%"), 6),
                ],
            },
            {
                "key": "income_stability",
                "kind": "single",
                "question": gettext_lazy("How stable is your income?"),
                "options": [
                    _opt("unstable", gettext_lazy("Unstable or none"), 0),
                    _opt("partly", gettext_lazy("Partly stable"), 2),
                    _opt("stable", gettext_lazy("Stable"), 4),
                ],
            },
            {
                "key": "emergency_fund",
                "kind": "single",
                "question": gettext_lazy("Do you have a reserve for unexpected expenses?"),
                "options": [
                    _opt("none", gettext_lazy("No"), 0),
                    _opt("under_3m", gettext_lazy("Up to 3 months of expenses"), 2),
                    _opt("3_6m", gettext_lazy("3–6 months"), 4),
                    _opt("over_6m", gettext_lazy("More than 6 months"), 6),
                ],
            },
            {
                "key": "liquidity_need",
                "kind": "single",
                "question": gettext_lazy("Might you need this money before the end of the term?"),
                "options": [
                    _opt("likely", gettext_lazy("Yes, quite likely"), 0),
                    _opt("maybe", gettext_lazy("Maybe part of it"), 3),
                    _opt("unlikely", gettext_lazy("No, these are long-term funds"), 6),
                ],
            },
            {
                "key": "horizon",
                "kind": "single",
                "question": gettext_lazy("For how long are you investing?"),
                "options": [
                    _opt("1", gettext_lazy("Up to 1 year"), 0),
                    _opt("3", gettext_lazy("1–3 years"), 2),
                    _opt("5", gettext_lazy("3–5 years"), 4),
                    _opt("7", gettext_lazy("5–10 years"), 6),
                    _opt("15", gettext_lazy("Over 10 years"), 8),
                ],
            },
            {
                "key": "age_band",
                "kind": "single",
                "optional": True,
                "question": gettext_lazy("Your age (optional)"),
                "options": [
                    _opt("under_30", gettext_lazy("Under 30"), 3),
                    _opt("30_45", "30–45", 3),
                    _opt("45_60", "45–60", 2),
                    _opt("over_60", "60+", 1),
                ],
                "neutral": 2,
            },
        ],
    },
    {
        "key": "tolerance",
        "title": gettext_lazy("Attitude to risk"),
        "items": [
            {
                "key": "self_word",
                "kind": "single",
                "question": gettext_lazy("How would a close friend describe you in money matters?"),
                "options": [
                    _opt("very_cautious", gettext_lazy("Very cautious"), 1),
                    _opt("cautious", gettext_lazy("Cautious"), 2),
                    _opt("balanced", gettext_lazy("Balanced"), 3),
                    _opt("risk_taker", gettext_lazy("Willing to take risks"), 4),
                ],
            },
            {
                "key": "sure_vs_gamble",
                "kind": "single",
                "question": gettext_lazy(
                    "Which would you choose: a guaranteed +$1,000, or a 50% chance of +$3,000 "
                    "(otherwise nothing)?"
                ),
                "options": [
                    _opt("sure", gettext_lazy("The guaranteed +$1,000"), 1),
                    _opt("gamble", gettext_lazy("The 50% chance of +$3,000"), 4),
                    _opt("unsure", gettext_lazy("Hard to say"), 2),
                ],
            },
            {
                "key": "range_choice",
                "kind": "single",
                "question": gettext_lazy(
                    "Pick the range of one-year results you would be comfortable with (on $10,000):"
                ),
                "options": [
                    _opt("r1", gettext_lazy("−2% … +6% (−$200 … +$600)"), 1),
                    _opt("r2", gettext_lazy("−8% … +12% (−$800 … +$1,200)"), 2),
                    _opt("r3", gettext_lazy("−15% … +20% (−$1,500 … +$2,000)"), 3),
                    _opt("r4", gettext_lazy("−25% … +30% (−$2,500 … +$3,000)"), 4),
                    _opt("r5", gettext_lazy("−40% … +45% (−$4,000 … +$4,500)"), 5),
                ],
            },
            {
                "key": "drawdown",
                "kind": "single",
                "question": gettext_lazy("The portfolio fell 20% in a month. What would you do?"),
                "options": [
                    _opt("sell_all", gettext_lazy("Sell everything to avoid further losses"), 1),
                    _opt("sell_part", gettext_lazy("Sell part of it"), 2),
                    _opt("hold", gettext_lazy("Hold, without buying more"), 3),
                    _opt("buy_more", gettext_lazy("Buy more — it is an opportunity"), 4),
                ],
            },
            {
                "key": "regret",
                "kind": "single",
                "question": gettext_lazy(
                    "You missed a rally because you did not buy. Does that bother you more than "
                    "losing the same amount?"
                ),
                "options": [
                    _opt("loss_hurts", gettext_lazy("The loss hurts more"), 1),
                    _opt("same", gettext_lazy("About the same"), 2),
                    _opt("missed_hurts", gettext_lazy("The missed gain hurts more"), 3),
                ],
            },
            {
                "key": "comfort_check",
                "kind": "scale",
                "min": 1,
                "max": 5,
                "question": gettext_lazy(
                    "“I stay calm when the portfolio value moves by a few percent in a day.”"
                ),
                "options": [
                    _opt("1", gettext_lazy("Strongly disagree"), 1),
                    _opt("2", gettext_lazy("Disagree"), 2),
                    _opt("3", gettext_lazy("Neutral"), 3),
                    _opt("4", gettext_lazy("Agree"), 4),
                    _opt("5", gettext_lazy("Strongly agree"), 5),
                ],
            },
            {
                "key": "loss_lottery",
                "kind": "single",
                "question": gettext_lazy(
                    "A coin flip: if you lose, you pay $100. What is the smallest win that makes "
                    "the game acceptable?"
                ),
                "options": [
                    _opt("100", "$100", 4),
                    _opt("150", "$150", 3),
                    _opt("200", "$200", 2),
                    _opt("300", "$300", 1),
                    _opt("never", gettext_lazy("I would not play at any price"), 0),
                ],
            },
        ],
    },
    {
        "key": "behaviour",
        "title": gettext_lazy("Habits"),
        "items": [
            {
                "key": "check_frequency",
                "kind": "single",
                "question": gettext_lazy("How often will you check the portfolio?"),
                "options": [
                    _opt("daily", gettext_lazy("Daily")),
                    _opt("weekly", gettext_lazy("Weekly")),
                    _opt("monthly", gettext_lazy("Monthly")),
                    _opt("rarely", gettext_lazy("Rarely")),
                ],
            },
            {
                "key": "decision_style",
                "kind": "single",
                "question": gettext_lazy("What matters most to you in explanations?"),
                "options": [
                    _opt("brief", gettext_lazy("Brief — the essentials")),
                    _opt("numbers", gettext_lazy("With numbers and quotes")),
                    _opt("novice", gettext_lazy("Step by step, as for a beginner")),
                ],
            },
            {
                "key": "bias_self",
                "kind": "multi",
                "optional": True,
                "question": gettext_lazy("Which of these is true about you? (optional)"),
                "options": [
                    _opt("sell_winners", gettext_lazy("I sell winners too early")),
                    _opt("hold_losers", gettext_lazy("I hold losing positions until they recover")),
                    _opt("follow_crowd", gettext_lazy("I buy what everyone is talking about")),
                    _opt("none", gettext_lazy("None of these")),
                ],
            },
        ],
    },
    {
        "key": "goal",
        "title": gettext_lazy("Goal"),
        "items": [
            {
                "key": "goal",
                "kind": "single",
                "question": gettext_lazy("What is the main goal of this portfolio?"),
                "options": [
                    _opt("preserve", gettext_lazy("Protect capital from inflation")),
                    _opt("income", gettext_lazy("Regular income (dividends)")),
                    _opt("growth", gettext_lazy("Capital growth")),
                    _opt("aggressive_growth", gettext_lazy("Maximum growth, I accept the risk")),
                ],
            },
            {
                "key": "budget",
                "kind": "amount",
                "optional": True,
                "money": True,
                "question": gettext_lazy(
                    "How much do you plan to invest in this portfolio? (USD, optional)"
                ),
                "options": [],
            },
            {
                "key": "contribution_monthly",
                "kind": "amount",
                "optional": True,
                "money": True,
                "question": gettext_lazy("Planned monthly contribution (USD, optional)"),
                "options": [],
            },
            {
                "key": "target_amount",
                "kind": "amount",
                "optional": True,
                "money": True,
                "show_if": {"goal": ["growth", "aggressive_growth"]},
                "question": gettext_lazy("Target amount (USD, optional)"),
                "options": [],
            },
            {
                "key": "target_date",
                "kind": "date",
                "optional": True,
                "show_if": {"goal": ["growth", "aggressive_growth"]},
                "question": gettext_lazy("Target date (optional)"),
                "options": [],
            },
        ],
    },
    {
        "key": "constraints",
        "title": gettext_lazy("Constraints"),
        "items": [
            {
                "key": "excluded_sectors",
                "kind": "multi",
                "optional": True,
                "dynamic": "sectors",
                "question": gettext_lazy("Which sectors do you want to exclude?"),
                "options": [],
            },
            {
                "key": "excluded_industries",
                "kind": "multi",
                "optional": True,
                "dynamic": "industries",
                "question": gettext_lazy("Exclude particular industries?"),
                "options": [],
            },
            {
                "key": "excluded_tickers",
                "kind": "tickers",
                "optional": True,
                "question": gettext_lazy("Companies that must not be in the portfolio"),
                "options": [],
            },
            {
                "key": "max_position",
                "kind": "single",
                "default_from": "cap",
                "question": gettext_lazy("Maximum share of one company"),
                "options": [
                    _opt("0.05", "5%"),
                    _opt("0.08", "8%"),
                    _opt("0.10", "10%"),
                    _opt("0.15", "15%"),
                    _opt("0.20", "20%"),
                    _opt("0.25", "25%"),
                ],
            },
            {
                "key": "max_sector",
                "kind": "single",
                "default_from": "sector",
                "question": gettext_lazy("Maximum share of one sector"),
                "options": [
                    _opt("0.25", "25%"),
                    _opt("0.30", "30%"),
                    _opt("0.35", "35%"),
                    _opt("0.40", "40%"),
                    _opt("0.50", "50%"),
                    _opt("1", gettext_lazy("No limit")),
                ],
            },
            {
                "key": "min_cash",
                "kind": "single",
                "default_from": "cash",
                "question": gettext_lazy("Minimum cash share in the portfolio"),
                "options": [
                    _opt("0", "0%"),
                    _opt("0.05", "5%"),
                    _opt("0.10", "10%"),
                    _opt("0.20", "20%"),
                ],
            },
        ],
    },
]

ITEMS: dict[str, dict[str, Any]] = {
    item["key"]: {**item, "block": block["key"]} for block in BLOCKS for item in block["items"]
}
SCORED_BLOCKS = ("knowledge", "capacity", "tolerance")


def is_visible(item: dict[str, Any], answers: dict) -> bool:
    cond = item.get("show_if")
    if not cond:
        return True
    return all(str(answers.get(key)) in allowed for key, allowed in cond.items())


def _points(item: dict[str, Any], answers: dict) -> tuple[int, int, int] | None:
    """(points, min, max) of one scored item, or ``None`` when it is not scored/visible."""
    if item["block"] not in SCORED_BLOCKS:
        return None
    if item.get("score") == "count":
        chosen = answers.get(item["key"]) or []
        return (min(len(chosen), 3), 0, 3) if is_visible(item, answers) else (0, 0, 0)
    scored = [o for o in item["options"] if "points" in o]
    if not scored:
        return None
    lo, hi = min(o["points"] for o in scored), max(o["points"] for o in scored)
    if not is_visible(item, answers):
        return None
    value = answers.get(item["key"])
    if value is None or str(value) == "":
        neutral = item.get("neutral")
        return (neutral, lo, hi) if neutral is not None else (lo, lo, hi)
    option = next((o for o in scored if o["value"] == str(value)), None)
    return (option["points"] if option else lo, lo, hi)


def sub_scores(answers: dict) -> dict[str, int]:
    totals: dict[str, list[int]] = {b: [0, 0, 0] for b in SCORED_BLOCKS}
    for item in ITEMS.values():
        got = _points(item, answers)
        if got is None:
            continue
        pts, lo, hi = got
        acc = totals[item["block"]]
        acc[0] += pts
        acc[1] += lo
        acc[2] += hi
    out: dict[str, int] = {}
    for block, (pts, lo, hi) in totals.items():
        out[block] = round((pts - lo) / (hi - lo) * 100) if hi > lo else 0
    return out


def composite_score(knowledge: int, capacity: int, tolerance: int) -> int:
    """Willingness never exceeds capacity; low knowledge costs at most one band."""
    bounded = min(tolerance, capacity)
    return round(0.75 * bounded + 0.25 * min(bounded, knowledge + 30))


def band_for(score: int) -> str:
    index = sum(1 for t in BAND_THRESHOLDS if score >= t)
    return BANDS[index]


def required_return_pct(
    budget: float | None,
    target: float | None,
    target_date: date | None,
    monthly: float | None,
    today: date | None = None,
) -> float | None:
    """Annual return needed to reach ``target`` from ``budget`` (+ contributions) by the date."""
    if not target or target_date is None:
        return None
    today = today or date.today()
    years = (target_date - today).days / 365.25
    if years <= 0.25:
        return None
    start = float(budget or 0.0)
    annual = float(monthly or 0.0) * 12.0
    if start <= 0 and annual <= 0:
        return None

    def future_value(rate: float) -> float:
        if abs(rate) < 1e-9:
            return start + annual * years
        growth = (1.0 + rate) ** years
        return start * growth + annual * (growth - 1.0) / rate

    if future_value(0.0) >= target:
        return 0.0
    lo, hi = 0.0, 2.0
    if future_value(hi) < target:
        return round(hi * 100, 1)
    for _step in range(60):
        mid = (lo + hi) / 2
        if future_value(mid) < target:
            lo = mid
        else:
            hi = mid
    return round(hi * 100, 1)


def need_fit(required: float | None, goal: str, p50: float, p90: float) -> str:
    if goal in ("preserve", "income") or required is None:
        return "not_needed"
    if required <= p50:
        return "within"
    if required <= p90:
        return "stretch"
    return "unrealistic"


@dataclass(frozen=True, slots=True)
class Flag:
    code: str
    severity: str  # block | warn | info
    jump_to: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ProfileParameters:
    questionnaire_version: str
    band: str
    score: int
    knowledge_score: int
    capacity_score: int
    tolerance_score: int
    risk_tolerance: str
    goal: str
    horizon_years: int
    drawdown_reaction: str
    excluded_sectors: list[str]
    excluded_industries: list[str]
    excluded_tickers: list[str]
    max_position_weight: float
    max_sector_weight: float
    min_cash_weight: float
    sigma_scale: float
    covariance_window_months: int
    rebalance_frequency: str
    default_tilt: float
    loss_aversion: float | None
    behaviour: dict[str, Any]
    budget_amount: float | None
    contribution_monthly: float | None
    target_amount: float | None
    target_date: date | None
    required_return_pct: float | None
    need_fit: str
    range_floor_pct: float
    range_ceiling_pct: float
    overrides: dict[str, float]  # limit key → band default when the person chose otherwise

    @property
    def label(self) -> str:
        return {
            "defensive": _("very cautious"),
            "cautious": _("cautious"),
            "balanced": _("balanced"),
            "growth": _("growth-oriented"),
            "aggressive": _("aggressive"),
        }[self.band]

    @property
    def defaults(self) -> dict[str, float]:
        return dict(BAND_DEFAULTS[self.band])

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["label"] = self.label
        data["defaults"] = self.defaults
        if self.target_date:
            data["target_date"] = self.target_date.isoformat()
        return data


def _float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _date(value: Any) -> date | None:
    if isinstance(value, date):
        return value
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _list(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value]


class ProfileMapper:
    """answers → ProfileParameters + flags. Missing answers count as the most cautious option."""

    @staticmethod
    def visible_items(answers: dict) -> list[dict[str, Any]]:
        return [item for item in ITEMS.values() if is_visible(item, answers)]

    @staticmethod
    def validate(answers: dict) -> list[str]:
        """Human-readable problems; empty when the answers are complete and valid."""
        errors: list[str] = []
        for item in ProfileMapper.visible_items(answers):
            key, kind = item["key"], item["kind"]
            value = answers.get(key)
            empty = value is None or value == "" or value == []
            if empty:
                if not item.get("optional"):
                    errors.append(_("No answer to the question “%(q)s”") % {"q": item["question"]})
                continue
            if kind in ("single", "scale"):
                if str(value) not in {o["value"] for o in item["options"]}:
                    errors.append(_("Invalid answer for “%(key)s”") % {"key": key})
            elif kind == "multi" and not item.get("dynamic"):
                allowed = {o["value"] for o in item["options"]}
                if not set(_list(value)) <= allowed:
                    errors.append(_("Invalid answer for “%(key)s”") % {"key": key})
            elif kind == "amount":
                number = _float(value)
                if number is None or number < 0 or number > 1e9:
                    errors.append(_("Invalid amount for “%(key)s”") % {"key": key})
            elif kind == "date" and _date(value) is None:
                errors.append(_("Invalid date for “%(key)s”") % {"key": key})
        return errors

    @staticmethod
    def map(
        answers: dict,
        *,
        reference: tuple[float, float] | None = None,
        today: date | None = None,
    ) -> ProfileParameters:
        scores = sub_scores(answers)
        score = composite_score(scores["knowledge"], scores["capacity"], scores["tolerance"])
        band = band_for(score)
        defaults = BAND_DEFAULTS[band]
        horizon = int(_float(answers.get("horizon")) or 1)
        liquidity = str(answers.get("liquidity_need", "likely"))
        default_cash = max({"likely": 0.10, "maybe": 0.05}.get(liquidity, 0.0), defaults["cash"])

        overrides: dict[str, float] = {}
        cap = _float(answers.get("max_position"))
        if cap is None:
            cap = defaults["cap"]
        elif abs(cap - defaults["cap"]) > 1e-9:
            overrides["max_position_weight"] = defaults["cap"]
        sector_cap = _float(answers.get("max_sector"))
        if sector_cap is None:
            sector_cap = defaults["sector"]
        elif abs(sector_cap - defaults["sector"]) > 1e-9:
            overrides["max_sector_weight"] = defaults["sector"]
        min_cash = _float(answers.get("min_cash"))
        if min_cash is None:
            min_cash = default_cash
        elif abs(min_cash - default_cash) > 1e-9:
            overrides["min_cash_weight"] = default_cash

        goal = str(answers.get("goal") or "growth")
        budget = _float(answers.get("budget"))
        monthly = _float(answers.get("contribution_monthly"))
        target = (
            _float(answers.get("target_amount"))
            if goal in ("growth", "aggressive_growth")
            else None
        )
        target_date = _date(answers.get("target_date")) if target else None
        required = required_return_pct(budget, target, target_date, monthly, today=today)
        p50, p90 = reference or (REFERENCE_P50_PCT, REFERENCE_P90_PCT)
        floor, ceiling = RANGES.get(str(answers.get("range_choice")), RANGES["r3"])
        biases = [b for b in _list(answers.get("bias_self")) if b != "none"]
        return ProfileParameters(
            questionnaire_version=QUESTIONNAIRE_VERSION,
            band=band,
            score=score,
            knowledge_score=scores["knowledge"],
            capacity_score=scores["capacity"],
            tolerance_score=scores["tolerance"],
            risk_tolerance=BAND_TO_TOLERANCE[band],
            goal=goal,
            horizon_years=horizon,
            drawdown_reaction=str(answers.get("drawdown") or "hold"),
            excluded_sectors=_list(answers.get("excluded_sectors")),
            excluded_industries=_list(answers.get("excluded_industries")),
            excluded_tickers=[t.upper() for t in _list(answers.get("excluded_tickers"))],
            max_position_weight=cap,
            max_sector_weight=sector_cap,
            min_cash_weight=min_cash,
            sigma_scale=defaults["sigma"],
            covariance_window_months=12 if horizon <= 1 else 36 if horizon <= 7 else 60,
            rebalance_frequency="monthly" if horizon <= 1 else "quarterly",
            default_tilt=defaults["tilt"],
            loss_aversion=LOSS_AVERSION.get(str(answers.get("loss_lottery")), 2.0),
            behaviour={
                "alert_cadence": str(answers.get("check_frequency") or "weekly"),
                "explanation_depth": str(answers.get("decision_style") or "brief"),
                "bias_flags": biases,
            },
            budget_amount=budget,
            contribution_monthly=monthly,
            target_amount=target,
            target_date=target_date,
            required_return_pct=required,
            need_fit=need_fit(required, goal, p50, p90),
            range_floor_pct=floor,
            range_ceiling_pct=ceiling,
            overrides=overrides,
        )

    @staticmethod
    def flags(answers: dict, params: ProfileParameters) -> list[Flag]:
        """Consistency checks (ESMA-style); ``block`` flags must be accepted to submit."""
        out: list[Flag] = []
        band_index = BANDS.index(params.band)
        if params.horizon_years <= 1:
            out.append(Flag("short_horizon_equities", "block", ["horizon"]))
        if answers.get("liquidity_need") == "likely" and params.horizon_years >= 7:
            out.append(Flag("liquidity_vs_horizon", "warn", ["liquidity_need", "horizon"]))
        if params.tolerance_score - params.capacity_score >= 30:
            out.append(Flag("tolerance_above_capacity", "info", []))
        if params.capacity_score - params.tolerance_score >= 40:
            out.append(Flag("capacity_above_tolerance", "info", []))
        if params.knowledge_score < 30 and band_index >= 3:
            out.append(Flag("novice_aggressive", "info", []))
        if (params.goal == "aggressive_growth" and band_index <= 1) or (
            params.goal == "preserve" and band_index >= 3
        ):
            out.append(Flag("goal_vs_band", "warn", ["goal"]))
        if params.need_fit == "unrealistic":
            out.append(Flag("need_unrealistic", "warn", ["target_amount", "target_date", "budget"]))
        if answers.get("drawdown") == "sell_all" and band_index >= 2:
            out.append(Flag("sell_all_on_drawdown", "warn", ["drawdown", "range_choice"]))
        return out

    @staticmethod
    def explain(params: ProfileParameters) -> list[dict[str, Any]]:
        """Rows for «Як профіль впливає на оптимізацію», each with its source answers."""
        cadence = _("monthly") if params.rebalance_frequency == "monthly" else _("quarterly")
        exclusions = params.excluded_sectors + params.excluded_industries + params.excluded_tickers
        rows = [
            {
                "key": "band",
                "field": _("Risk level"),
                "value": params.label,
                "effect": _("trust in filing views σ ×%(scale).2f · default tilt %(tilt).1f")
                % {"scale": params.sigma_scale, "tilt": params.default_tilt},
                "sources": ["self_word", "range_choice", "drawdown", "wealth_share", "horizon"],
            },
            {
                "key": "max_position_weight",
                "field": _("Position cap"),
                "value": f"{params.max_position_weight * 100:.0f}%",
                "effect": _("upper bound of one company's weight"),
                "sources": ["max_position"],
                "override": params.overrides.get("max_position_weight"),
            },
            {
                "key": "max_sector_weight",
                "field": _("Sector cap"),
                "value": _("no limit")
                if params.max_sector_weight >= 1
                else f"{params.max_sector_weight * 100:.0f}%",
                "effect": _("upper bound of one sector's weight"),
                "sources": ["max_sector"],
                "override": params.overrides.get("max_sector_weight"),
            },
            {
                "key": "horizon",
                "field": _("Horizon"),
                "value": _("%(years)d y.") % {"years": params.horizon_years},
                "effect": _("covariance window %(months)d months · rebalancing %(cadence)s")
                % {"months": params.covariance_window_months, "cadence": cadence},
                "sources": ["horizon"],
            },
            {
                "key": "exclusions",
                "field": _("Exclusions"),
                "value": ", ".join(exclusions) or _("none"),
                "effect": _("hard constraints: weight = 0"),
                "sources": ["excluded_sectors", "excluded_industries", "excluded_tickers"],
            },
            {
                "key": "min_cash_weight",
                "field": _("Minimum cash"),
                "value": f"{params.min_cash_weight * 100:.0f}%",
                "effect": _(
                    "cash buffer the optimiser keeps out of the market; checked on the portfolio"
                ),
                "sources": ["min_cash", "liquidity_need", "self_word", "wealth_share"],
                "override": params.overrides.get("min_cash_weight"),
            },
            {
                "key": "range",
                "field": _("Comfortable one-year range"),
                "value": f"{params.range_floor_pct:+.0f}% … {params.range_ceiling_pct:+.0f}%",
                "effect": _("stress-test threshold and alerts on the portfolio page"),
                "sources": ["range_choice", "loss_lottery"],
            },
        ]
        return rows
