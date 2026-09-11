from rest_framework import serializers

from apps.analysis.models import Evidence, InvestmentView, MethodRun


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
