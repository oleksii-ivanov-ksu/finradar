from rest_framework import serializers

from apps.market.models import (
    AnalystConsensus,
    AnalystEstimate,
    CorporateEvent,
    Filing,
    FundamentalRecord,
    Instrument,
    PriceBar,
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
    class Meta(InstrumentListSerializer.Meta):
        fields = [
            *InstrumentListSerializer.Meta.fields,
            "cik",
            "currency",
            "profile",
            "profile_synced_at",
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
