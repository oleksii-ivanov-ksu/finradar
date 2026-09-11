"""Risk questionnaire and the deterministic mapping answers → optimiser parameters.

The mapping is the contract shown to the user on the «Профіль ризику» screen («Як
профіль впливає на оптимізацію»); keep the two in sync. Labels are Ukrainian because
they are rendered verbatim by the frontend.
"""

from dataclasses import dataclass

QUESTIONNAIRE: list[dict] = [
    {
        "key": "experience",
        "question": "Який у вас досвід інвестування?",
        "options": [
            {"value": "none", "label": "Ще не інвестував(ла)", "points": 0},
            {"value": "basic", "label": "Депозити, ОВДП або кілька акцій", "points": 8},
            {"value": "active", "label": "Регулярно інвестую в акції чи фонди", "points": 15},
            {"value": "pro", "label": "Професійно працюю з ринком", "points": 20},
        ],
    },
    {
        "key": "goal",
        "question": "Яка головна мета цього портфеля?",
        "options": [
            {"value": "preserve", "label": "Зберегти капітал від інфляції", "points": 0},
            {"value": "income", "label": "Регулярний дохід (дивіденди)", "points": 5},
            {"value": "growth", "label": "Зростання капіталу", "points": 12},
            {
                "value": "aggressive_growth",
                "label": "Максимальне зростання, готовий(а) до ризику",
                "points": 20,
            },
        ],
    },
    {
        "key": "horizon",
        "question": "На який строк ви інвестуєте?",
        "options": [
            {"value": "1", "label": "До 1 року", "points": 0},
            {"value": "3", "label": "1–3 роки", "points": 6},
            {"value": "7", "label": "3–10 років", "points": 14},
            {"value": "15", "label": "Понад 10 років", "points": 20},
        ],
    },
    {
        "key": "drawdown",
        "question": "Портфель впав на 20 % за місяць. Що ви зробите?",
        "options": [
            {"value": "sell_all", "label": "Продам усе, щоб не втратити більше", "points": 0},
            {"value": "sell_part", "label": "Продам частину", "points": 6},
            {"value": "hold", "label": "Триматиму, не докуповуватиму", "points": 13},
            {"value": "buy_more", "label": "Докуплю — це можливість", "points": 20},
        ],
    },
    {
        "key": "liquidity",
        "question": "Чи можуть вам знадобитися ці гроші раптово?",
        "options": [
            {"value": "likely", "label": "Так, цілком імовірно", "points": 0},
            {"value": "maybe", "label": "Можливо, частина", "points": 8},
            {"value": "unlikely", "label": "Ні, це довгострокові кошти", "points": 20},
        ],
    },
    {
        "key": "excluded_sectors",
        "question": "Які сектори ви хочете виключити? (необов'язково)",
        "multiple": True,
        "options": [
            {"value": "Tobacco", "label": "Тютюн"},
            {"value": "Gambling", "label": "Гральний бізнес"},
            {"value": "Energy", "label": "Нафта і газ"},
            {"value": "Defense", "label": "Оборона"},
            {"value": "Financial Services", "label": "Фінанси"},
        ],
    },
    {
        "key": "max_position",
        "question": "Яку максимальну частку може займати одна акція?",
        "options": [
            {"value": "0.05", "label": "5 %"},
            {"value": "0.10", "label": "10 %"},
            {"value": "0.15", "label": "15 %"},
            {"value": "0.25", "label": "25 %"},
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
        return {"low": "консервативний", "moderate": "помірний", "high": "агресивний"}[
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
                return False, f"Немає відповіді на питання «{question['question']}»"
            if str(value) not in {o["value"] for o in question["options"]}:
                return False, f"Недопустима відповідь для «{key}»"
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
        """Rows for «Як профіль впливає на оптимізацію»."""
        return [
            {
                "field": "Ризик-толерантність",
                "value": params.label,
                "effect": f"ліміт частки позиції ≤ {params.max_position_weight:.0%} · масштаб довіри до поглядів σ ×{params.sigma_scale:.1f}",
            },
            {
                "field": "Горизонт",
                "value": f"{params.horizon_years} р.",
                "effect": f"вікно коваріації {params.covariance_window_months} міс · ребаланс {'щомісяця' if params.rebalance_frequency == 'monthly' else 'щоквартально'}",
            },
            {
                "field": "Виключені сектори",
                "value": ", ".join(params.excluded_sectors) or "немає",
                "effect": "жорсткі обмеження: вага = 0",
            },
            {
                "field": "Реакція на просадку −20 %",
                "value": params.drawdown_reaction,
                "effect": "стрес-тест + сповіщення при перевищенні ліміту",
            },
        ]
