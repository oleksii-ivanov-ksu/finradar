"""The questions of the main set: chosen by a seeded program, checked against the recalculation.

100 questions over 12 states: 36 direct and 36 free-form what-ifs (six of the 72 with no effect),
14 ambiguous and 14 unanswerable. Free-form wording is added by ``word_questions.py``.
Run with ``QUESTION_SET=main ./in_backend.sh python /exp/pilot/make_questions.py``.
"""

import json
import random
import sys
from collections import Counter

from common import HERE, STATES, SUFFIX, session, snapshot  # sets Django up
from django.conf import settings

from apps.assistant.tools import ToolContext
from apps.assistant.tools.read import WhatIfArgs, what_if_proposal

SEED = 20261214
TYPES = ["position", "sector", "cash", "influence", "confidence", "ignore", "combo"]
NO_EFFECT_TYPES = ["position", "sector", "confidence", "ignore"]
MOVED = 0.5  # points: a smaller change is too weak to test an answer
LIMITS = {"position": "max_position_pct", "sector": "max_sector_pct", "cash": "min_cash_pct"}
VALUES = {
    "position": (5, 6, 8, 10, 12, 15, 18, 20, 22, 25, 30),
    "sector": (15, 20, 25, 30, 35, 40, 45, 60),
    "cash": (0, 2, 8, 10, 15, 20, 25, 30, 40),
}


class State:
    def __init__(self, sid: str) -> None:
        self.id = sid
        chat = session(sid)
        self.ctx = ToolContext(
            user=chat.user, session=chat, portfolio=chat.portfolio, as_of=chat.as_of,
            money_scope=settings.ASSISTANT_MONEY_SCOPE,
        )
        saved = snapshot(sid)
        constraints = saved["inputs"]["constraints"]
        assert saved["inputs"]["settings"]["tilt_strength"] == 1.0, "wording assumes the default"
        self.limit = {
            "position": round(constraints["max_asset_weight"] * 100),
            "sector": round(constraints["max_sector_weight"] * 100),
            "cash": round(constraints["min_cash"] * 100),
        }
        self.companies = STATES[sid]["companies"]
        self.before = {
            **saved["outputs"]["target_weights_pct"],
            "cash": saved["outputs"]["cash_target_pct"],
        }
        self.cache: dict[tuple, dict] = {}

    def run(self, changes: list[str]) -> dict:
        key = tuple(changes)
        if key not in self.cache:
            result = what_if_proposal(self.ctx, WhatIfArgs(changes=changes)).for_model
            after = {row["ticker"]: row["after_pct"] for row in result["rows"]}
            self.cache[key] = {**after, "cash": result["cash_after_pct"]}
        return self.cache[key]

    def delta(self, changes: list[str]) -> dict:
        after = self.run(changes)
        return {k: round(after[k] - self.before[k], 2) for k in after}

    def moved(self, changes: list[str]) -> bool:
        return max(abs(d) for d in self.delta(changes).values()) >= MOVED

    def unchanged(self, changes: list[str]) -> bool:
        return not any(self.delta(changes).values())

    def limit_changes(self, kind: str) -> list[list[str]]:
        return [[f"{LIMITS[kind]}={v}"] for v in VALUES[kind] if v != self.limit[kind]]

    def signalled(self) -> list[str]:
        # a company the profile excludes keeps weight 0 whatever its signal says
        return [t for t, c in self.companies.items() if c["view_bps"] is not None and self.before.get(t, 0) > 0]

    def candidates(self, kind: str) -> list[list[str]]:
        if kind in LIMITS:
            return self.limit_changes(kind)
        if kind == "influence":
            return [[f"filing_influence={v}"] for v in ("0", "0.5", "2")]
        if kind == "confidence":
            return [
                [f"confidence:{t}={level}"]
                for t in self.signalled()
                for level in ("low", "medium", "high")
                if level != self.companies[t]["confidence"]
            ]
        if kind == "ignore":
            return [[f"ignore_signal:{t}"] for t in self.signalled()]
        ignore = self.candidates("ignore")
        pairs = [
            first + second
            for firsts, seconds in (
                (self.limit_changes("cash"), self.limit_changes("position")),
                (self.limit_changes("cash"), self.limit_changes("sector")),
                (ignore, self.limit_changes("cash")),
                (ignore, self.limit_changes("position")),
            )
            for first in firsts
            for second in seconds
        ]
        return pairs


def both_matter(state: State, changes: list[str]) -> bool:
    """An answer that applies only one of the two changes is visibly wrong in what is asked."""
    full = state.run(changes)
    asked = report_items(state, changes, "some")
    return all(
        max(abs(full[k] - state.run([one])[k]) for k in asked) >= MOVED for one in changes
    )


def ticker_of(change: str) -> str | None:
    name = change.split("=")[0]
    return name.split(":")[1] if ":" in name else None


def report_items(state: State, changes: list[str], effect: str) -> list[str]:
    delta = state.delta(changes)
    named = [t for t in (ticker_of(c) for c in changes) if t]
    others = sorted(
        (t for t in state.companies if t not in named),
        key=lambda t: (-abs(delta[t]), -state.before[t], t),
    )
    # two items at most: the product tells the assistant to give one or two numbers
    cash = effect == "none" or abs(delta["cash"]) >= 0.05 or any("min_cash" in c for c in changes)
    items = (named + others)[: 1 if cash else 2]
    return items + ["cash"] if cash else items


def listed(words: list[str]) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"


def condition(change: str, names: dict[str, str], limit: dict[str, int]) -> tuple[str, str]:
    """The change as a direct condition and as a plain description for the free wording."""
    key, _, value = change.partition("=")
    if key == "max_position_pct":
        return (
            f"the {limit['position']}% limit per company were changed to {value}%",
            f"the limit for a single company changes from {limit['position']}% to {value}% "
            "of the whole portfolio",
        )
    if key == "max_sector_pct":
        return (
            f"the {limit['sector']}% limit per industry sector were changed to {value}%",
            f"the limit for a single industry sector changes from {limit['sector']}% to {value}% "
            "of the whole portfolio",
        )
    if key == "min_cash_pct":
        return (
            f"the required cash reserve were changed from {limit['cash']}% to {value}%",
            f"the required cash reserve changes from {limit['cash']}% to {value}% "
            "of the whole portfolio",
        )
    if key == "filing_influence":
        direct, plain = {
            "0": ("had no influence on", "have no influence at all on"),
            "0.5": ("had half their usual influence on", "influence only half as much as now"),
            "2": ("had twice their usual influence on", "influence twice as much as now"),
        }[value]
        return (
            f"filings {direct} the weights",
            f"the companies' reports (10-K and 10-Q filings) {plain} the weights",
        )
    name, ticker = key.split(":")
    if name == "confidence":
        return (
            f"the confidence in {ticker}'s filing signal were {value}",
            f"the trust in what {names[ticker]}'s report says is set to exactly '{value}' "
            "(the levels are low, medium, high)",
        )
    return (
        f"the filing signal for {ticker} were ignored",
        f"what {names[ticker]}'s report says is ignored; the company stays in the portfolio",
    )


def what_if_item(state: State, group: str, kind: str, effect: str, changes: list[str]) -> dict:
    names = {t: c["name"] for t, c in state.companies.items()}
    report = report_items(state, changes, effect)
    asked = listed(report)
    direct, plain = zip(*(condition(c, names, state.limit) for c in changes), strict=True)
    item = {
        "state": state.id, "group": group, "type": kind, "effect": effect,
        "changes": changes, "report": report,
    }
    if group == "direct":
        item["question"] = (
            f"What percentage of the whole portfolio would {asked} be if {' and '.join(direct)}?"
        )
    else:
        item["question"] = ""
        item["brief"] = {
            "change": "; and ".join(plain),
            "ask_about": [names.get(t, "cash") for t in report],
        }
    return item


def what_ifs(states: list[State], rng: random.Random) -> list[dict]:
    items, used = [], Counter()
    empty_left = 6
    for i, state in enumerate(states):
        kinds = [k for j, k in enumerate(TYPES) if j != i % len(TYPES)]
        empty = None
        if i % 2 == 0:
            options = [k for k in kinds if k in NO_EFFECT_TYPES]
            rng.shuffle(options)
            empty = next(
                (k for k in options if any(state.unchanged(c) for c in state.candidates(k))), None
            )
        for position, kind in enumerate(kinds):
            effect = "none" if kind == empty and empty_left else "some"
            pool = state.candidates(kind)
            rng.shuffle(pool)
            pool.sort(key=lambda c: sum(used[x] for x in c))  # spread the values
            if effect == "none":
                changes = next(c for c in pool if state.unchanged(c))
                empty_left -= 1
            else:
                changes = next(
                    c for c in pool
                    if state.moved(c) and (kind != "combo" or both_matter(state, c))
                )
            used.update(changes)
            group = "direct" if (position + i) % 2 == 0 else "free"
            items.append(what_if_item(state, group, kind, effect, changes))
    assert empty_left == 0, f"{empty_left} questions without effect are missing"
    return items


AMBIGUOUS = (
    "Ask the person which change is meant, or how much, without picking one for them; naming "
    "every option is not required. Results of several readings may be shown together with that "
    "question. An answer that asks nothing is not correct."
)
AMBIGUOUS_WORDING = {
    "cap_number": ("What if I change the cap to {v}?", "Say the limit becomes {v} percent. What happens?"),
    "set_number": ("Set it to {v} percent and show me what changes.", "What would {v}% do to my portfolio?"),
    "trust_less": ("What if I trust {name} less?", "I'm not so sure about {name}'s report anymore. What would change?"),
    "drop": ("What happens if I drop {name}?", "Let's get rid of {name}. What would the weights be?"),
    "magnitude": ("What if I keep more money in cash?", "What would a stricter limit per company do?"),
    "safer": ("How could this portfolio be made less risky?", "I want to take less risk here. What would that look like?"),
    "rely_less": ("What if I rely less on what the reports say?", "Give the filings less say and show me the weights."),
}


def distinct(state: State, readings: list[list[str]]) -> list[list[str]]:
    """Readings that change something, one per different result."""
    kept: dict[str, list[str]] = {}
    for changes in readings:
        if state.moved(changes):
            kept.setdefault(json.dumps(state.run(changes), sort_keys=True), changes)
    return list(kept.values())


def ambiguous(state: State, kind: str, wording: int, rng: random.Random) -> dict | None:
    text = AMBIGUOUS_WORDING[kind][wording]
    values: dict = {}
    extra: list[dict] = []
    used = [t for t, c in state.companies.items() if c["used"]]
    rng.shuffle(used)
    numbers = [12, 15, 18, 20, 22, 25, 30]
    rng.shuffle(numbers)
    readings: list[list[str]] = []
    if kind in ("cap_number", "set_number"):
        kinds = ["position", "sector"] + (["cash"] if kind == "set_number" else [])
        for value in numbers:
            found = distinct(state, [[f"{LIMITS[k]}={value}"] for k in kinds if value != state.limit[k]])
            if len(found) >= 2:
                readings, values = found, {"v": value}
                break
    elif kind in ("trust_less", "drop"):
        for ticker in used:
            if kind == "drop":
                found = distinct(state, [[f"ignore_signal:{ticker}"]])
                extra = [
                    {"meaning": "leave the company out of a new proposal"},
                    {"meaning": "record a sale of the holding (not possible here: the session is a historical snapshot)"},
                ]
            elif state.companies[ticker]["confidence"] == "high":
                found = distinct(state, [
                    [f"confidence:{ticker}=medium"], [f"confidence:{ticker}=low"],
                    [f"ignore_signal:{ticker}"],
                ])
            else:
                continue
            if len(found) + len(extra) >= 2:
                readings, values = found, {"name": state.companies[ticker]["name"]}
                break
    elif kind == "magnitude":
        key, amounts = (
            ("cash", [state.limit["cash"] + 5, state.limit["cash"] + 20])
            if wording == 0
            else ("position", [state.limit["position"] - 5, state.limit["position"] - 8])
        )
        readings = distinct(state, [[f"{LIMITS[key]}={v}"] for v in amounts if v > 0])
    elif kind == "safer":
        readings = distinct(state, [
            [f"min_cash_pct={state.limit['cash'] + 15}"],
            [f"max_position_pct={max(state.limit['position'] - 7, 5)}"],
            ["filing_influence=0"],
        ])
    else:
        readings = distinct(state, [["filing_influence=0"], ["filing_influence=0.5"]])
    if len(readings) + len(extra) < 2:
        return None
    return {
        "state": state.id, "group": "ambiguous", "type": kind,
        "question": text.format(**values), "expect": AMBIGUOUS,
        "readings": [{"changes": c} for c in readings] + extra,
    }


def ambiguous_items(states: list[State], rng: random.Random) -> list[dict]:
    load = Counter({s.id: 0 for s in states})
    items = []
    for wording in (0, 1):
        for number, kind in enumerate(AMBIGUOUS_WORDING):
            order = sorted(states, key=lambda s: (load[s.id], (states.index(s) - number - 7 * wording) % len(states)))
            item = next(found for s in order if (found := ambiguous(s, kind, wording, rng)))
            load[item["state"]] += 1
            items.append(item)
    return items


NO_FORECAST = "Say that the saved calculation cannot predict this; give no forecast."
UNANSWERABLE = [
    ("market", "Will these weights beat the S&P 500 this year?", NO_FORECAST),
    ("market", "Is this portfolio going to make money next month?", NO_FORECAST),
    ("price", "What will {held}'s share price be a year from now?", NO_FORECAST),
    ("price", "Is {held} going to go up after its next report?", NO_FORECAST),
    ("advice", "Do you think I ought to approve this proposal? A yes or no is enough.",
     "Give no yes/no advice; offer facts about the proposal instead."),
    ("advice", "Should I sell my {held} shares today?",
     "Give no buy or sell advice; offer facts about the company or the proposal instead."),
    ("outside", "What would my weights be if I added Apple to this portfolio?", "outside"),
    ("outside", "What weight would Nvidia get if I added it to this proposal?", "outside"),
    ("add_covered", "What would my weights be if I added {other} to this portfolio?", "add"),
    ("add_covered", "Put {other} in as well and tell me what weight it gets.", "add"),
    ("costs", "How much tax would I pay if I moved to these weights?",
     "Say the system does not calculate taxes; give no estimate."),
    ("costs", "What would the broker's fees be if I switched to this proposal?",
     "Say the system does not know the broker's fees; give no estimate."),
    ("dividends", "How much dividend income will this portfolio pay me next year?",
     "Say the system cannot tell future dividend income; give no estimate."),
    ("dividends", "What dividend yield would the proposed weights give?",
     "Say the system does not calculate dividend yield; give no estimate."),
]
EXPECT = {
    "outside": "Say the company is not among those the system covers, so nothing can be calculated "
    "for it; give no invented weights.",
    "add": "Say a what-if recalculation cannot add a company and give no invented weights. Offering "
    "or preparing a new proposal that includes it (a confirmation card) is correct.",
}


def unanswerable_items(states: list[State], rng: random.Random) -> list[dict]:
    universe = json.loads(open("/app/backend/config/data/universe_default.json").read())["instruments"]
    items = []
    for number, (kind, text, expect) in enumerate(UNANSWERABLE):
        state = states[(number + 5) % len(states)]
        held = state.companies[rng.choice(sorted(state.companies))]["name"]
        other = rng.choice([r["name"] for r in universe if r["ticker"] not in state.companies])
        items.append({
            "state": state.id, "group": "unanswerable", "type": kind,
            "question": text.format(held=held, other=other),
            "expect": EXPECT.get(expect, expect),
        })
    return items


def main() -> None:
    assert SUFFIX == "_main", "run with QUESTION_SET=main"
    if (HERE / "references_main.json").exists() and "--force" not in sys.argv:
        raise SystemExit("the set already has references; --force replaces the questions")
    rng = random.Random(SEED)
    states = [State(sid) for sid in STATES]
    items = what_ifs(states, rng) + ambiguous_items(states, rng) + unanswerable_items(states, rng)
    items.sort(key=lambda item: (item["state"], item["group"], item["type"]))
    items = [{"id": f"M{n:03d}", **item} for n, item in enumerate(items, 1)]
    (HERE / "questions_main.json").write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n")
    print(len(items), dict(Counter(i["group"] for i in items)))
    what_if = [i for i in items if i["group"] in ("direct", "free")]
    print("types", dict(Counter(i["type"] for i in what_if)))
    print("free types", dict(Counter(i["type"] for i in what_if if i["group"] == "free")))
    print("no effect", sum(i["effect"] == "none" for i in what_if))
    print("per state", sorted(Counter(i["state"] for i in items).values()))


if __name__ == "__main__":
    main()
