"""Pre-written Sofia conversations for demo accounts.

A demo account cannot talk to Sofia (read-only rule), so the demo login seeds a few chats
that show what she does: every number and block comes from the real read tools run
against the freshly seeded portfolio; only the prose is templated. Nothing here calls the
model.
"""

import logging
from datetime import date

from django.utils import formats
from django.utils.translation import gettext as _
from django.utils.translation import override

from apps.assistant import blocks as bb
from apps.assistant.models import ChatMessage, ChatSession
from apps.assistant.tools.base import ToolContext, ToolError, ToolResult
from apps.assistant.tools.read import (
    ExplainPositionArgs,
    GetProfileArgs,
    GetSignalArgs,
    OverviewArgs,
    explain_position,
    get_portfolio_overview,
    get_profile,
    get_signal,
)
from apps.portfolios.models import Portfolio

logger = logging.getLogger(__name__)


def _date(value) -> str:
    """ISO date string → the active locale's short date."""
    try:
        return formats.date_format(date.fromisoformat(str(value)[:10]), "SHORT_DATE_FORMAT")
    except (TypeError, ValueError):
        return str(value or "")


def _run(ctx: ToolContext, fn, args) -> ToolResult | None:
    try:
        return fn(ctx, args)
    except ToolError:
        return None
    except Exception:  # noqa: BLE001 - a seed must never break the login
        logger.exception("demo chat seed: %s failed", getattr(fn, "__name__", fn))
        return None


def _session(user, portfolio: Portfolio, title: str, question: str) -> ChatSession:
    session = ChatSession.objects.create(user=user, portfolio=portfolio, title=title[:120])
    ChatMessage.objects.create(session=session, role=ChatMessage.Role.USER, text=question)
    return session


def _answer(session: ChatSession, text: str, result: ToolResult | None, extra=()) -> None:
    blocks = [bb.text(text)] + (list(result.blocks) if result else []) + list(extra)
    citations = list(result.citations) if result and result.citations else []
    ChatMessage.objects.create(
        session=session,
        role=ChatMessage.Role.ASSISTANT,
        text=text,
        blocks=bb.assign_ids(blocks),
        citations=citations,
        model="demo-seed",
        context_digest="demo",
    )


def seed_demo_chats(user, portfolio: Portfolio, language: str = "en") -> int:
    """Create the demo conversations; returns how many sessions were written."""
    lang = "uk" if str(language).lower().startswith("uk") else "en"
    with override(lang):
        ctx = ToolContext(user=user, session=None, portfolio=portfolio, as_of=None, language=lang)
        created = 0

        # 1. What is in the portfolio
        overview = _run(ctx, get_portfolio_overview, OverviewArgs())
        session = _session(
            user,
            portfolio,
            _("What is in my portfolio?"),
            _("What is in my portfolio and which positions are the largest?"),
        )
        if overview:
            top = overview.for_model.get("positions") or []
            total = overview.for_model.get("total_value") or 0
            cash = overview.for_model.get("cash")
            cash_pct = (cash / total * 100) if cash is not None and total else None
            names = ", ".join(
                f"{p['ticker']} {p['weight']:.1f}%" for p in top[:3] if p.get("weight") is not None
            )
            text = _(
                "You hold %(n)d companies; shares are of the whole portfolio including cash. "
                "The largest are %(top)s. Cash is %(cash)s — the optimiser keeps at least the "
                "minimum from your profile there. Shares below are as of %(date)s."
            ) % {
                "n": overview.for_model.get("positions_count", len(top)),
                "top": names or "—",
                "cash": f"{cash_pct:.1f}%" if cash_pct is not None else _("shown in the table"),
                "date": _date(overview.for_model.get("as_of", "")),
            }
        else:
            text = _("The portfolio has no priced positions yet.")
        _answer(session, text, overview, [bb.link("portfolio.analysis", style="link")])
        created += 1

        # 2. Filing signals behind the holdings
        signals = _run(ctx, get_signal, GetSignalArgs())
        session = _session(
            user,
            portfolio,
            _("What do the latest filings say?"),
            _("What do the latest reports say about my companies?"),
        )
        if signals and signals.for_model.get("companies"):
            companies = [c for c in signals.for_model["companies"] if c.get("latest")]
            positive = sum(1 for c in companies if c["latest"]["view_bps"] > 0)
            negative = sum(1 for c in companies if c["latest"]["view_bps"] < 0)
            strongest = max(companies, key=lambda c: c["latest"]["view_bps"], default=None)
            text = _(
                "Of your companies %(n)d have an analysed 10-K/10-Q: %(pos)d with a positive "
                "view, %(neg)d negative. The strongest signal is %(ticker)s (%(bps)+d bps, "
                "confidence %(conf)s) from its %(form)s of %(date)s. A view is the model's "
                "self-assessment of the filing text, not a forecast; the sources are listed below."
            ) % {
                "n": len(companies),
                "pos": positive,
                "neg": negative,
                "ticker": strongest["ticker"] if strongest else "—",
                "bps": strongest["latest"]["view_bps"] if strongest else 0,
                "conf": _(strongest["latest"]["confidence"]) if strongest else "—",
                "form": strongest["latest"].get("filing_type", "") if strongest else "",
                "date": _date(strongest["latest"].get("filing_date", "")) if strongest else "",
            }
        else:
            text = _("None of your companies has an analysed report yet.")
        _answer(session, text, signals, [bb.link("screener", style="link")])
        created += 1

        # 3. Why the largest position has its share
        top_rows = (overview.for_model.get("positions") if overview else None) or []
        first_position = portfolio.positions.select_related("instrument").first()
        ticker = (
            top_rows[0]["ticker"]
            if top_rows
            else (first_position.instrument.ticker if first_position else None)
        )
        if ticker:
            explanation = _run(ctx, explain_position, ExplainPositionArgs(ticker=ticker))
            session = _session(
                user,
                portfolio,
                _("Why %(ticker)s has this share") % {"ticker": ticker},
                _("Why does %(ticker)s have such a share in my portfolio?") % {"ticker": ticker},
            )
            if explanation:
                text = _(
                    "The share of %(ticker)s follows the chain «share ← view ← facts ← quotes»: "
                    "the current share is what your operations bought; a proposal would move it "
                    "towards the target only on a confident positive filing view and within your "
                    "position cap. The details and the verbatim quotes from the report are below."
                ) % {"ticker": ticker}
            else:
                text = _(
                    "%(ticker)s has no analysed report yet, so its share stays where your "
                    "operations left it — no view lifts or lowers it."
                ) % {"ticker": ticker}
            _answer(session, text, explanation, [bb.link("company", ticker=ticker, style="link")])
            created += 1

        # 4. The risk profile and what it drives
        profile = _run(ctx, get_profile, GetProfileArgs())
        session = _session(
            user,
            portfolio,
            _("My risk profile"),
            _("What is my risk profile and how does it affect the optimisation?"),
        )
        if profile:
            data = profile.for_model
            text = _(
                "Your level is «%(label)s» (%(score)d of 100): knowledge %(k)d, financial capacity "
                "%(c)d, attitude to risk %(t)d. It bounds the optimiser — one company at most "
                "%(cap)s%%, one sector at most %(sector)s, at least %(cash)s%% in cash — and sets "
                "how much the filing views may move the shares. The level is a set of constraints, "
                "not a judgement of you; every answer can be changed on the profile page."
            ) % {
                "label": data["label"],
                "score": data["scores"]["composite"],
                "k": data["scores"]["knowledge"],
                "c": data["scores"]["capacity"],
                "t": data["scores"]["tolerance"],
                "cap": f"{data['max_position_weight_pct']:.0f}",
                "sector": (
                    f"{data['max_sector_weight_pct']:.0f}%"
                    if data.get("max_sector_weight_pct") is not None
                    else _("no limit")
                ),
                "cash": f"{data['min_cash_pct']:.0f}",
            }
        else:
            text = _("The risk profile has not been filled in yet.")
        _answer(session, text, profile)
        created += 1
        return created
