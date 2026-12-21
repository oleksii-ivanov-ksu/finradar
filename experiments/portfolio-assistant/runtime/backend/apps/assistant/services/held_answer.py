"""Text shown instead of an explanation whose numbers do not match the recalculation."""

_TEXT = {
    "en": {
        "intro": "I am not showing my explanation: some of its numbers do not match the "
        "calculation. Here is the recalculation itself, as shares of total portfolio value:",
        "changed": "Change computed",
        "cash": "Cash",
        "saved": "The saved proposal and the portfolio are unchanged.",
        "max_position_pct": "limit per company {0}%",
        "max_sector_pct": "limit per sector {0}%",
        "min_cash_pct": "minimum cash {0}%",
        "filing_influence": "influence of filings {0}",
        "confidence": "confidence in {1}: {0}",
        "ignore_signal": "signal for {1} ignored",
    },
    "uk": {
        "intro": "Пояснення не показую: частина чисел у ньому не збігається з розрахунком. "
        "Ось сам перерахунок, частки від вартості портфеля разом із грошима:",
        "changed": "Порахована зміна",
        "cash": "Гроші",
        "saved": "Збережену пропозицію і портфель не змінено.",
        "max_position_pct": "ліміт на компанію {0}%",
        "max_sector_pct": "ліміт на сектор {0}%",
        "min_cash_pct": "мінімум грошей {0}%",
        "filing_influence": "вплив звітів {0}",
        "confidence": "впевненість щодо {1}: {0}",
        "ignore_signal": "сигнал щодо {1} не враховано",
    },
    "ru": {
        "intro": "Объяснение не показываю: часть чисел в нём не совпадает с расчётом. "
        "Вот сам пересчёт, доли от стоимости портфеля вместе с деньгами:",
        "changed": "Посчитанное изменение",
        "cash": "Деньги",
        "saved": "Сохранённое предложение и портфель не изменены.",
        "max_position_pct": "лимит на компанию {0}%",
        "max_sector_pct": "лимит на сектор {0}%",
        "min_cash_pct": "минимум денег {0}%",
        "filing_influence": "влияние отчётов {0}",
        "confidence": "уверенность по {1}: {0}",
        "ignore_signal": "сигнал по {1} не учтён",
    },
}
_LEVELS = {
    "uk": {"low": "низька", "medium": "середня", "high": "висока"},
    "ru": {"low": "низкая", "medium": "средняя", "high": "высокая"},
}


def _change(applied: str, language: str) -> str:
    """Human wording of one ``what_if_proposal`` change string."""
    words = _TEXT[language]
    key, _, value = applied.partition("=")
    name, _, ticker = key.partition(":")
    value = _LEVELS.get(language, {}).get(value, value)
    return words[name].format(value, ticker)


def held_answer(results: list[dict], language: str) -> str:
    """Render the recalculation results themselves; every number comes from the tool."""
    language = language if language in _TEXT else "en"
    words = _TEXT[language]

    def share(value: float) -> str:
        shown = f"{value:.2f}%"
        return shown if language == "en" else shown.replace(".", ",")

    lines = [words["intro"]]
    for result in results:
        changes = "; ".join(_change(item, language) for item in result["applied"])
        lines.append(f"\n{words['changed']}: {changes}.")
        lines += [
            f"- {row['ticker']}: {share(row['before_pct'])} → {share(row['after_pct'])}"
            for row in result["rows"]
        ]
        lines.append(
            f"- {words['cash']}: {share(result['cash_before_pct'])} → "
            f"{share(result['cash_after_pct'])}"
        )
    lines.append(f"\n{words['saved']}")
    return "\n".join(lines)
