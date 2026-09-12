"""Historical outcome distribution of the tracked universe under a constraint set.

Backed by ``finradar_core.portfolio.rolling_outcomes``; the universe close frame is
cached for a day and each constraint hash for a week (``market`` namespace, so a price
sync invalidates both). Always disclose: today's universe composition (survivorship),
no fees or taxes, cash earns nothing, an illustration and not a forecast.
"""

import hashlib
import json
import logging
from dataclasses import asdict
from datetime import date
from io import StringIO
from typing import Any

import pandas as pd

from apps.market.models import Instrument
from apps.market.services.price_service import PriceService
from apps.users.services.questionnaire import INDUSTRY_SCREENS
from core.cache import cached, versioned_key
from finradar_core.portfolio import rolling_outcomes

logger = logging.getLogger(__name__)

HISTORY_START = date(2003, 1, 1)
FRAME_TTL = 24 * 3600
RESULT_TTL = 7 * 24 * 3600


class OutcomesService:
    @staticmethod
    def _frame() -> tuple[pd.DataFrame, dict[str, str], dict[str, str]]:
        instruments = list(Instrument.objects.filter(is_tracked=True, is_active=True))
        sectors = {i.ticker: i.sector or "unknown" for i in instruments}
        industries = {i.ticker: i.industry or "" for i in instruments}

        def produce() -> str:
            frame = PriceService.close_frame(instruments, HISTORY_START, date.today())
            return frame.to_json(orient="split", date_format="iso")

        raw = cached(versioned_key("market", "outcomes-frame"), FRAME_TTL, produce)
        frame = pd.read_json(StringIO(raw), orient="split")
        frame.index = pd.to_datetime(frame.index)
        return frame, sectors, industries

    @classmethod
    def compute(
        cls,
        *,
        max_asset_weight: float,
        max_sector_weight: float = 1.0,
        min_cash: float = 0.0,
        excluded_sectors: list[str] | None = None,
        excluded_industries: list[str] | None = None,
        excluded_tickers: list[str] | None = None,
    ) -> dict[str, Any] | None:
        spec = {
            "cap": round(max_asset_weight, 4),
            "sector": round(max_sector_weight, 4),
            "cash": round(min_cash, 4),
            "xs": sorted(excluded_sectors or []),
            "xi": sorted(excluded_industries or []),
            "xt": sorted(t.upper() for t in (excluded_tickers or [])),
        }
        digest = hashlib.sha1(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]

        def produce() -> dict[str, Any] | None:
            try:
                frame, sectors, industries = cls._frame()
            except Exception:  # noqa: BLE001 - optional illustration
                logger.exception("outcomes frame failed")
                return None
            banned_industries = {ind for key in spec["xi"] for ind in INDUSTRY_SCREENS.get(key, [])}
            keep = [
                t
                for t in frame.columns
                if t not in spec["xt"]
                and sectors.get(t) not in spec["xs"]
                and industries.get(t) not in banned_industries
            ]
            frame = frame[keep].dropna(axis=1, how="all")
            if frame.shape[1] < 2:
                return None
            try:
                result = rolling_outcomes(
                    frame,
                    sectors,
                    max_asset_weight=spec["cap"],
                    max_sector_weight=spec["sector"],
                    min_cash=spec["cash"],
                )
            except ValueError:
                return None
            return {
                **asdict(result),
                "constraints": spec,
                "universe_size": int(frame.shape[1]),
                "benchmark": None,
                "notes": ["survivorship", "no_fees", "cash_zero", "not_forecast"],
            }

        return cached(versioned_key("market", "outcomes", digest), RESULT_TTL, produce)

    @classmethod
    def reference(
        cls, max_asset_weight: float, max_sector_weight: float
    ) -> tuple[float, float] | None:
        """(p50, p90) of the tool for the need-fit verdict, or ``None`` when unavailable."""
        out = cls.compute(max_asset_weight=max_asset_weight, max_sector_weight=max_sector_weight)
        if not out:
            return None
        return float(out["p50"]), float(out["p90"])
