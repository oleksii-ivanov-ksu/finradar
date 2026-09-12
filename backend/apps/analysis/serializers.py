from rest_framework import serializers

from apps.analysis.models import Evidence, InvestmentView, MethodRun
from apps.market.models import CorporateEvent


class EvidenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Evidence
        fields = ["position", "quote", "grounded", "score", "method"]
        read_only_fields = fields


class ViewListSerializer(serializers.ModelSerializer):
    ticker = serializers.CharField(source="instrument.ticker", read_only=True)
    filing_id = serializers.UUIDField(read_only=True)
    edgar_url = serializers.CharField(read_only=True)

    class Meta:
        model = InvestmentView
        fields = [
            "id",
            "ticker",
            "filing_id",
            "filing_type",
            "filing_date",
            "fiscal_period",
            "view_date",
            "available_at",
            "view_bps",
            "confidence",
            "architecture_id",
            "source",
            "grounding",
            "edgar_url",
        ]
        read_only_fields = fields


class ViewDetailSerializer(ViewListSerializer):
    evidence = EvidenceSerializer(many=True, read_only=True)
    quant = serializers.SerializerMethodField()

    @staticmethod
    def get_quant(view: InvestmentView) -> dict:
        """The quant context as the model saw it; when the earnings surprise was not
        available at generation time, fill it from the provider's earnings calendar
        (latest report on or before the view date) and say so via ``surprise_source``."""
        quant = dict(view.quant or {})
        if (
            quant.get("eps_surprise_pct") is not None
            and quant.get("revenue_surprise_pct") is not None
        ):
            return quant
        event = (
            CorporateEvent.objects.filter(
                instrument=view.instrument,
                kind=CorporateEvent.Kind.EARNINGS,
                date__lte=view.view_date,
            )
            .order_by("-date")
            .first()
        )
        if event is None:
            return quant
        payload = event.payload or {}
        for key, actual, estimate in (
            ("eps_surprise_pct", "epsActual", "epsEstimated"),
            ("revenue_surprise_pct", "revenueActual", "revenueEstimated"),
        ):
            if quant.get(key) is None and payload.get(actual) and payload.get(estimate):
                quant[key] = round(
                    (float(payload[actual]) - float(payload[estimate]))
                    / abs(float(payload[estimate]))
                    * 100,
                    2,
                )
                quant["surprise_source"] = "calendar"
                quant["surprise_date"] = event.date.isoformat()
        return quant

    class Meta(ViewListSerializer.Meta):
        fields = [
            *ViewListSerializer.Meta.fields,
            "reasoning",
            "quant",
            "model",
            "published_at",
            "evidence",
        ]
        read_only_fields = fields


class MethodRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = MethodRun
        fields = [
            "id",
            "filing",
            "method_version",
            "architecture_id",
            "model",
            "prompt_version",
            "prompt_hash",
            "status",
            "started_at",
            "finished_at",
            "input_tokens",
            "output_tokens",
            "error",
        ]
        read_only_fields = fields
