from rest_framework import serializers

from apps.market.models import (
    AnalystConsensus,
    AnalystEstimate,
    CorporateEvent,
    EconomicIndicator,
    Filing,
    FinancialMetricRecord,
    FundamentalRecord,
    InsiderStat,
    InsiderTrade,
    Instrument,
    InstrumentQuote,
    MetricsSnapshot,
    NewsItem,
    PriceBar,
    RevenueSegment,
    SectorSnapshot,
    TreasuryRate,
)


class InstrumentListSerializer(serializers.ModelSerializer):
    last_price = serializers.SerializerMethodField()
    last_filing = serializers.SerializerMethodField()

    class Meta:
        model = Instrument
        fields = [
            "id",
            "ticker",
            "name",
            "sector",
            "industry",
            "sub_industry",
            "exchange",
            "country",
            "market_cap",
            "is_tracked",
            "fmp_coverage",
            "tags",
            "last_price",
            "last_filing",
        ]
        read_only_fields = fields

    def get_last_price(self, obj) -> dict | None:
        if getattr(obj, "last_price_date", None) is None:
            return None
        return {"date": obj.last_price_date.isoformat(), "close": str(obj.last_price_close)}

    def get_last_filing(self, obj) -> dict | None:
        if getattr(obj, "last_filing_date", None) is None:
            return None
        return {"form": obj.last_filing_form, "filing_date": obj.last_filing_date.isoformat()}


class InstrumentDetailSerializer(InstrumentListSerializer):
    quote = serializers.SerializerMethodField()
    performance = serializers.SerializerMethodField()
    sector_context = serializers.SerializerMethodField()

    @staticmethod
    def get_quote(instrument: Instrument) -> dict | None:
        quote = getattr(instrument, "quote", None)
        return InstrumentQuoteSerializer(quote).data if quote else None

    @staticmethod
    def get_performance(instrument: Instrument) -> dict:
        """Price change over standard horizons from our own EOD bars (percent)."""
        from datetime import timedelta

        bars = list(instrument.prices.order_by("-date").values_list("date", "close")[:1300])
        if not bars:
            return {}
        last_date, last_close = bars[0]
        by_date = dict(bars)

        def change(days: int | None, ytd: bool = False) -> float | None:
            if ytd:
                target = last_date.replace(month=1, day=1) - timedelta(days=1)
            else:
                target = last_date - timedelta(days=days)
            # walk back to the last bar on/before the target date
            candidates = [d for d in by_date if d <= target]
            if not candidates:
                return None
            base = by_date[max(candidates)]
            return round((float(last_close) / float(base) - 1) * 100, 2) if base else None

        return {
            "as_of": last_date.isoformat(),
            "1D": change(1),
            "5D": change(7),
            "1M": change(30),
            "3M": change(91),
            "6M": change(182),
            "YTD": change(None, ytd=True),
            "1Y": change(365),
            "3Y": change(365 * 3),
            "5Y": change(365 * 5),
        }

    @staticmethod
    def get_sector_context(instrument: Instrument) -> dict | None:
        """Latest sector / industry averages (day change, P/E) for the company's classification."""
        latest = SectorSnapshot.objects.filter(level="sector").order_by("-date").first()
        if latest is None:
            return None
        sector = SectorSnapshot.objects.filter(
            date=latest.date, level="sector", name=instrument.sector
        ).first()
        industry = SectorSnapshot.objects.filter(
            date=latest.date, level="industry", name=instrument.industry
        ).first()
        return {
            "date": latest.date.isoformat(),
            "sector": SectorSnapshotSerializer(sector).data if sector else None,
            "industry": SectorSnapshotSerializer(industry).data if industry else None,
        }

    class Meta(InstrumentListSerializer.Meta):
        fields = [
            *InstrumentListSerializer.Meta.fields,
            "cik",
            "currency",
            "profile",
            "profile_synced_at",
            "quote",
            "performance",
            "sector_context",
        ]
        read_only_fields = fields


class PriceBarSerializer(serializers.ModelSerializer):
    class Meta:
        model = PriceBar
        fields = ["date", "open", "high", "low", "close", "volume", "source"]
        read_only_fields = fields


class FilingSerializer(serializers.ModelSerializer):
    ticker = serializers.CharField(source="instrument.ticker", read_only=True)

    class Meta:
        model = Filing
        fields = [
            "id",
            "ticker",
            "form",
            "filing_date",
            "published_at",
            "available_at",
            "edgar_url",
            "document_url",
            "status",
            "sections_found",
            "source",
        ]
        read_only_fields = fields


class FundamentalRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = FundamentalRecord
        fields = [
            "id",
            "statement",
            "period_type",
            "fiscal_year",
            "fiscal_period",
            "period_end",
            "published_at",
            "available_at",
            "currency",
            "unit",
            "values",
            "quality_status",
            "source",
        ]
        read_only_fields = fields


class CorporateEventSerializer(serializers.ModelSerializer):
    ticker = serializers.CharField(source="instrument.ticker", read_only=True, default=None)

    class Meta:
        model = CorporateEvent
        fields = ["id", "ticker", "kind", "date", "title", "country", "impact", "payload"]
        read_only_fields = fields


class AnalystEstimateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnalystEstimate
        fields = [
            "id",
            "period_end",
            "period_type",
            "eps_avg",
            "eps_low",
            "eps_high",
            "revenue_avg",
            "revenue_low",
            "revenue_high",
            "num_analysts_eps",
            "num_analysts_revenue",
            "retrieved_at",
            "source",
        ]
        read_only_fields = fields


class AnalystConsensusSerializer(serializers.ModelSerializer):
    total = serializers.IntegerField(read_only=True)
    upside_pct = serializers.SerializerMethodField()

    @staticmethod
    def get_upside_pct(row: AnalystConsensus) -> float | None:
        """Consensus target versus the latest close, in percent."""
        last = row.instrument.prices.order_by("-date").values_list("close", flat=True).first()
        if not last or not row.target_consensus:
            return None
        return round((row.target_consensus / float(last) - 1) * 100, 1)

    class Meta:
        model = AnalystConsensus
        fields = [
            "strong_buy",
            "buy",
            "hold",
            "sell",
            "strong_sell",
            "total",
            "consensus",
            "target_high",
            "target_low",
            "target_consensus",
            "target_median",
            "target_last_quarter_avg",
            "target_last_quarter_count",
            "target_last_year_avg",
            "target_last_year_count",
            "upside_pct",
            "recent_grades",
            "rating_history",
            "source",
            "retrieved_at",
        ]
        read_only_fields = fields


class InstrumentQuoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = InstrumentQuote
        fields = [
            "price",
            "change",
            "change_pct",
            "volume",
            "day_low",
            "day_high",
            "year_low",
            "year_high",
            "price_avg_50",
            "price_avg_200",
            "open",
            "previous_close",
            "market_cap",
            "quote_at",
            "retrieved_at",
        ]
        read_only_fields = fields


class TreasuryRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = TreasuryRate
        fields = [
            "date",
            "month1",
            "month3",
            "month6",
            "year1",
            "year2",
            "year5",
            "year10",
            "year20",
            "year30",
        ]
        read_only_fields = fields


class SectorSnapshotSerializer(serializers.ModelSerializer):
    class Meta:
        model = SectorSnapshot
        fields = ["date", "exchange", "level", "name", "average_change", "pe"]
        read_only_fields = fields


class EconomicIndicatorSerializer(serializers.ModelSerializer):
    class Meta:
        model = EconomicIndicator
        fields = ["name", "date", "value"]
        read_only_fields = fields


class MetricsSnapshotSerializer(serializers.ModelSerializer):
    key_figures = serializers.SerializerMethodField()

    @staticmethod
    def get_key_figures(row: MetricsSnapshot) -> dict:
        from apps.market.services import KEY_FIGURES

        merged = {**row.key_metrics_ttm, **row.ratios_ttm}
        return {ours: merged.get(theirs) for theirs, ours in KEY_FIGURES.items()}

    class Meta:
        model = MetricsSnapshot
        fields = [
            "key_figures",
            "scores",
            "dcf",
            "rating",
            "shares",
            "employees",
            "sec_profile",
            "peers",
            "retrieved_at",
        ]
        read_only_fields = fields


class FinancialMetricRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinancialMetricRecord
        fields = [
            "kind",
            "period_type",
            "fiscal_year",
            "fiscal_period",
            "period_end",
            "available_at",
            "values",
        ]
        read_only_fields = fields


class RevenueSegmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = RevenueSegment
        fields = [
            "kind",
            "period_type",
            "fiscal_year",
            "fiscal_period",
            "period_end",
            "currency",
            "data",
        ]
        read_only_fields = fields


class InsiderTradeSerializer(serializers.ModelSerializer):
    class Meta:
        model = InsiderTrade
        fields = [
            "filing_date",
            "transaction_date",
            "reporting_name",
            "type_of_owner",
            "transaction_type",
            "acquisition_or_disposition",
            "direct_or_indirect",
            "form_type",
            "securities_transacted",
            "price",
            "securities_owned",
            "security_name",
            "url",
        ]
        read_only_fields = fields


class InsiderStatSerializer(serializers.ModelSerializer):
    class Meta:
        model = InsiderStat
        fields = [
            "year",
            "quarter",
            "acquired_transactions",
            "disposed_transactions",
            "total_acquired",
            "total_disposed",
            "total_purchases",
            "total_sales",
        ]
        read_only_fields = fields


class NewsItemSerializer(serializers.ModelSerializer):
    ticker = serializers.CharField(source="instrument.ticker", read_only=True, default=None)

    class Meta:
        model = NewsItem
        fields = ["ticker", "kind", "published_at", "publisher", "site", "title", "url", "image"]
        read_only_fields = fields
