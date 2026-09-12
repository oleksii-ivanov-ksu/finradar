"""Mark-to-market of a portfolio at a date. Missing prices make the valuation
*incomplete* (flagged), never zero."""

from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import Decimal

from apps.market.models import PriceBar
from apps.portfolios.models import Portfolio

TWO = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class PositionValue:
    ticker: str
    name: str
    sector: str
    quantity: Decimal
    avg_cost: Decimal
    price: Decimal | None
    price_date: date | None
    prev_close: Decimal | None
    invested: Decimal
    value: Decimal | None
    weight: float | None
    day_change_pct: float | None
    day_pnl: Decimal | None
    pnl: Decimal | None
    pnl_pct: float | None
    instrument_id: str = ""
    industry: str = ""


@dataclass(frozen=True, slots=True)
class PortfolioValuation:
    as_of: date
    cash: Decimal
    invested: Decimal
    market_value: Decimal
    total_value: Decimal
    pnl: Decimal
    pnl_pct: float | None
    day_pnl: Decimal
    complete: bool
    missing: list[str]
    positions: list[PositionValue] = field(default_factory=list)
    by_sector: dict[str, float] = field(default_factory=dict)


class ValuationService:
    @staticmethod
    def last_bars(
        instrument_ids: list, as_of: date
    ) -> dict[str, tuple[PriceBar | None, PriceBar | None]]:
        """(last, previous) bar per instrument on or before ``as_of``."""
        out: dict[str, tuple[PriceBar | None, PriceBar | None]] = {}
        window = PriceBar.objects.filter(
            instrument_id__in=instrument_ids, date__lte=as_of, date__gte=as_of - timedelta(days=14)
        ).order_by("instrument_id", "-date")
        for bar in window:
            key = str(bar.instrument_id)
            last, prev = out.get(key, (None, None))
            if last is None:
                out[key] = (bar, None)
            elif prev is None:
                out[key] = (last, bar)
        return out

    def valuate(self, portfolio: Portfolio, as_of: date | None = None) -> PortfolioValuation:
        as_of = as_of or date.today()
        positions = list(portfolio.positions.select_related("instrument"))
        bars = self.last_bars([p.instrument_id for p in positions], as_of)

        rows: list[PositionValue] = []
        missing: list[str] = []
        market_value = Decimal("0")
        invested = Decimal("0")
        day_pnl = Decimal("0")
        for position in positions:
            last, prev = bars.get(str(position.instrument_id), (None, None))
            price = last.close if last else None
            prev_close = prev.close if prev else None
            value = (position.quantity * price).quantize(TWO) if price is not None else None
            pos_invested = position.invested
            invested += pos_invested
            pnl = (value - pos_invested).quantize(TWO) if value is not None else None
            pos_day = (
                ((price - prev_close) * position.quantity).quantize(TWO)
                if price is not None and prev_close
                else None
            )
            if value is None:
                missing.append(position.instrument.ticker)
            else:
                market_value += value
                day_pnl += pos_day or Decimal("0")
            rows.append(
                PositionValue(
                    ticker=position.instrument.ticker,
                    name=position.instrument.name,
                    sector=position.instrument.sector,
                    quantity=position.quantity,
                    avg_cost=position.avg_cost,
                    price=price,
                    price_date=last.date if last else None,
                    prev_close=prev_close,
                    invested=pos_invested,
                    value=value,
                    weight=None,
                    day_change_pct=float((price - prev_close) / prev_close * 100)
                    if price is not None and prev_close
                    else None,
                    day_pnl=pos_day,
                    pnl=pnl,
                    pnl_pct=float(pnl / pos_invested * 100)
                    if pnl is not None and pos_invested
                    else None,
                    instrument_id=str(position.instrument_id),
                    industry=position.instrument.industry or "",
                )
            )

        total = market_value + portfolio.cash
        by_sector: dict[str, float] = {}
        weighted: list[PositionValue] = []
        for row in rows:
            weight = float(row.value / total * 100) if row.value is not None and total else None
            if weight is not None:
                by_sector[row.sector or "Other"] = (
                    by_sector.get(row.sector or "Other", 0.0) + weight
                )
            weighted.append(replace(row, weight=weight))

        pnl = (market_value - invested).quantize(TWO)
        return PortfolioValuation(
            as_of=as_of,
            cash=portfolio.cash,
            invested=invested,
            market_value=market_value,
            total_value=total,
            pnl=pnl,
            pnl_pct=float(pnl / invested * 100) if invested else None,
            day_pnl=day_pnl,
            complete=not missing,
            missing=missing,
            positions=weighted,
            by_sector=by_sector,
        )

    @staticmethod
    def value_series(portfolio: Portfolio, start: date, end: date) -> list[dict]:
        """Daily total value reconstructed from the ledger (holdings + cash per day)."""
        txs = list(portfolio.transactions.order_by("executed_at", "created_at"))
        if not txs:
            return []
        instrument_ids = {t.instrument_id for t in txs if t.instrument_id}
        bars = (
            PriceBar.objects.filter(
                instrument_id__in=instrument_ids,
                date__gte=start - timedelta(days=10),
                date__lte=end,
            )
            .order_by("date")
            .values_list("instrument_id", "date", "close")
        )
        prices: dict[date, dict[str, Decimal]] = {}
        for instrument_id, day, close in bars:
            prices.setdefault(day, {})[str(instrument_id)] = close
        if not prices:
            return []

        holdings: dict[str, Decimal] = {}
        cash = Decimal("0")
        tx_index = 0
        last_close: dict[str, Decimal] = {}
        series: list[dict] = []
        for day in sorted(prices):
            while tx_index < len(txs) and txs[tx_index].executed_at.date() <= day:
                tx = txs[tx_index]
                cash += tx.amount
                if tx.instrument_id and tx.kind in ("buy", "sell"):
                    key = str(tx.instrument_id)
                    holdings[key] = holdings.get(key, Decimal("0")) + (
                        tx.quantity if tx.kind == "buy" else -tx.quantity
                    )
                tx_index += 1
            last_close.update(prices[day])
            if day < start:
                continue
            value = cash + sum(
                q * last_close.get(k, Decimal("0")) for k, q in holdings.items() if q
            )
            series.append({"date": day.isoformat(), "value": float(value.quantize(TWO))})
        return series
