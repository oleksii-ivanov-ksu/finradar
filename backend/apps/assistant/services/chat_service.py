"""Sofia's turn: context + history + question → answer with resolved citations."""

import logging
import re
from datetime import date

from django.conf import settings
from django.db import transaction
from django.utils.translation import get_language
from django.utils.translation import gettext as _

from apps.assistant.models import ChatMessage, ChatSession
from apps.assistant.services.context_builder import AssistantContext, ContextBuilder
from finradar_core.pipeline import ChatClient, OpenAICompatibleClient

logger = logging.getLogger(__name__)

HISTORY_TURNS = 6
_CITATION_RE = re.compile(r"\[(view|quote):([0-9a-f-]{36})(?:#(\d+))?\]")
# A trailing "Джерела:" list made only of markers, e.g. "Джерела:\n- [1]\n- [2]"
_SOURCES_BLOCK_RE = re.compile(
    r"\n+\**(?:Джерела|Sources)\**:?\**\s*(?:\n?\s*[-*•]?\s*\[\d*\]\s*[.,;]?)*\s*$", re.IGNORECASE
)

SYSTEM_PROMPT = """You are Sofia, the assistant of the FinRadar service. You explain the system's \
decisions in plain language and ALWAYS rely only on the provided context.

Rules:
- Short answer first (1–2 sentences), then details.
- Explain shares through the chain: share ← filing view ← quotes from the report.
- When you refer to a view or a quote, insert the marker exactly as [view:ID] or [quote:ID#N] \
from the context. Never invent markers, quotes, numbers or facts that are not in the context.
- If the context has no data for the answer, say so and point to where to look \
(the "Optimization" section, the company page, the screener).
- No personal buy/sell advice. You explain; the decision is the person's.
- You change nothing in the portfolio and execute no operations.
- Quotes from filings stay in English.
- Ukrainian wording when answering in Ukrainian: «погляд» (not view), «бп» — basis points, \
«впевненість» (висока/середня/низька).
- Do not append a separate "Sources" list — the interface renders sources from the markers.
- No Markdown headings or bold text; plain paragraphs and short "-" lists."""


class ChatService:
    def __init__(self, client: ChatClient | None = None, model: str | None = None) -> None:
        self._client = client or OpenAICompatibleClient(
            api_key=settings.OPENROUTER_API_KEY, base_url=settings.OPENROUTER_BASE_URL
        )
        self.model = model or settings.LLM_ASSISTANT_MODEL

    @staticmethod
    def create_session(user, portfolio, as_of: date | None = None) -> ChatSession:
        return ChatSession.objects.create(user=user, portfolio=portfolio, as_of=as_of, title="")

    @classmethod
    def get_or_create_session(cls, user, portfolio, as_of: date | None = None) -> ChatSession:
        session = (
            ChatSession.objects.filter(user=user, portfolio=portfolio, as_of=as_of)
            .order_by("-updated_at")
            .first()
        )
        return session or cls.create_session(user, portfolio, as_of)

    @transaction.atomic
    def ask(self, session: ChatSession, text: str) -> tuple[ChatMessage, str]:
        text = text.strip()
        if not text:
            return None, _("Empty question.")
        ChatMessage.objects.create(session=session, role=ChatMessage.Role.USER, text=text[:2000])
        if not session.title:
            # The first question names the conversation in the session list.
            session.title = text[:120]
            session.save(update_fields=["title"])
        context = ContextBuilder().build(
            session.portfolio,
            session.user,
            session.as_of,
            extra_tickers=self._mentioned_tickers(text),
        )
        history = list(session.messages.order_by("-created_at")[: HISTORY_TURNS * 2])[::-1]
        user_prompt = self._compose(context, history[:-1], text)
        lang = (
            "Answer in English."
            if (get_language() or "en").startswith("en")
            else "Відповідай українською мовою."
        )
        try:
            result = self._client.complete(
                model=self.model,
                system=f"{SYSTEM_PROMPT}\n- {lang}",
                user=user_prompt,
                temperature=0.2,
                max_tokens=900,
                json_mode=False,
            )
        except Exception as exc:  # noqa: BLE001 - surfaced to the user honestly
            logger.exception("assistant call failed")
            return None, _("The assistant is temporarily unavailable (%(err)s).") % {
                "err": type(exc).__name__
            }
        answer, citations = self._resolve(result.text, context)
        message = ChatMessage.objects.create(
            session=session,
            role=ChatMessage.Role.ASSISTANT,
            text=answer,
            citations=citations,
            model=self.model,
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
            context_digest=context.digest,
        )
        session.save(update_fields=["updated_at"])
        return message, ""

    @staticmethod
    def _mentioned_tickers(text: str) -> list[str]:
        return [t for t in re.findall(r"\b[A-Z]{1,5}\b", text) if t not in {"EPS", "USD", "S&P"}]

    @staticmethod
    def _compose(context: AssistantContext, history: list[ChatMessage], question: str) -> str:
        turns = "\n".join(f"{'User' if m.role == 'user' else 'Sofia'}: {m.text}" for m in history)
        return (
            f"CONTEXT (system data):\n{context.text}\n\n"
            + (f"PREVIOUS CONVERSATION:\n{turns}\n\n" if turns else "")
            + f"USER QUESTION: {question}\n\nSofia's answer:"
        )

    @staticmethod
    def _resolve(answer: str, context: AssistantContext) -> tuple[str, list[dict]]:
        """Turn [view:ID] / [quote:ID#n] markers into structured citations; strip them from the text."""
        citations: list[dict] = []
        seen: set[tuple[str, int | None]] = set()

        def replace(match: re.Match) -> str:
            kind, view_id, pos = match.group(1), match.group(2), match.group(3)
            view = context.views.get(view_id)
            if view is None:
                return ""
            position = int(pos) if pos is not None else None
            key = (view_id, position)
            if key not in seen:
                seen.add(key)
                quote = None
                if kind == "quote" and position is not None:
                    evidence = next(
                        (e for e in view.evidence.all() if e.position == position), None
                    )
                    quote = evidence.quote if evidence else None
                citations.append(
                    {
                        "view_id": view_id,
                        "ticker": view.instrument.ticker,
                        "filing_type": view.filing_type,
                        "filing_date": view.filing_date.isoformat(),
                        "view_bps": view.view_bps,
                        "confidence": view.confidence,
                        "edgar_url": view.edgar_url,
                        "quote": quote,
                        "position": position,
                    }
                )
            n = next(i for i, c in enumerate(citations) if (c["view_id"], c["position"]) == key) + 1
            return f"[{n}]"

        cleaned = _CITATION_RE.sub(replace, answer)
        cleaned = _SOURCES_BLOCK_RE.sub("", cleaned)  # the UI renders sources itself
        cleaned = re.sub(r"[ \t]+\n", "\n", cleaned).strip()
        return cleaned, citations
