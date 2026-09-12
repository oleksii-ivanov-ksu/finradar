from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from apps.market.models import Instrument
from apps.portfolios.models import Notification, Portfolio, Transaction


class PortfolioSerializer(serializers.ModelSerializer):
    profile_version_id = serializers.UUIDField(read_only=True)
    active_proposal_id = serializers.UUIDField(read_only=True, allow_null=True)
    profile_label = serializers.SerializerMethodField()

    class Meta:
        model = Portfolio
        fields = [
            "id",
            "name",
            "kind",
            "currency",
            "cash",
            "benchmark",
            "description",
            "target_amount",
            "target_date",
            "history_incomplete",
            "profile_version_id",
            "profile_label",
            "active_proposal_id",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "cash",
            "history_incomplete",
            "created_at",
            "updated_at",
            "profile_version_id",
            "profile_label",
            "active_proposal_id",
        ]

    def get_profile_label(self, obj) -> str | None:
        if obj.profile_version is None:
            return None
        from apps.users.services import ProfileService

        return ProfileService.parameters(obj.profile_version).label


class PositionValueSerializer(serializers.Serializer):
    instrument_id = serializers.CharField()
    ticker = serializers.CharField()
    name = serializers.CharField()
    sector = serializers.CharField()
    quantity = serializers.DecimalField(max_digits=18, decimal_places=6)
    avg_cost = serializers.DecimalField(max_digits=14, decimal_places=4)
    price = serializers.DecimalField(max_digits=14, decimal_places=4, allow_null=True)
    price_date = serializers.DateField(allow_null=True)
    invested = serializers.DecimalField(max_digits=16, decimal_places=2)
    value = serializers.DecimalField(max_digits=16, decimal_places=2, allow_null=True)
    weight = serializers.FloatField(allow_null=True)
    day_change_pct = serializers.FloatField(allow_null=True)
    day_pnl = serializers.DecimalField(max_digits=16, decimal_places=2, allow_null=True)
    pnl = serializers.DecimalField(max_digits=16, decimal_places=2, allow_null=True)
    pnl_pct = serializers.FloatField(allow_null=True)


class ValuationSerializer(serializers.Serializer):
    as_of = serializers.DateField()
    cash = serializers.DecimalField(max_digits=16, decimal_places=2)
    invested = serializers.DecimalField(max_digits=16, decimal_places=2)
    market_value = serializers.DecimalField(max_digits=16, decimal_places=2)
    total_value = serializers.DecimalField(max_digits=16, decimal_places=2)
    pnl = serializers.DecimalField(max_digits=16, decimal_places=2)
    pnl_pct = serializers.FloatField(allow_null=True)
    day_pnl = serializers.DecimalField(max_digits=16, decimal_places=2)
    complete = serializers.BooleanField()
    missing = serializers.ListField(child=serializers.CharField())
    positions = PositionValueSerializer(many=True)
    by_sector = serializers.DictField(child=serializers.FloatField())


class TransactionSerializer(serializers.ModelSerializer):
    ticker = serializers.CharField(source="instrument.ticker", read_only=True, default=None)

    class Meta:
        model = Transaction
        fields = [
            "id",
            "kind",
            "ticker",
            "quantity",
            "price",
            "amount",
            "fee",
            "cash_after",
            "executed_at",
            "note",
        ]
        read_only_fields = fields


class TransactionCreateSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=Transaction.Kind.choices)
    ticker = serializers.CharField(required=False, allow_blank=True)
    quantity = serializers.DecimalField(max_digits=18, decimal_places=6, required=False, default=0)
    price = serializers.DecimalField(max_digits=14, decimal_places=4, required=False, default=0)
    amount = serializers.DecimalField(
        max_digits=16, decimal_places=2, required=False, allow_null=True, default=None
    )
    fee = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, default=0)
    executed_at = serializers.DateTimeField()
    note = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        ticker = (attrs.pop("ticker", "") or "").upper()
        attrs["instrument"] = None
        if ticker:
            instrument = Instrument.objects.filter(ticker=ticker).first()
            if instrument is None:
                raise serializers.ValidationError({"ticker": _("Unknown ticker.")})
            attrs["instrument"] = instrument
        return attrs


class ProposalCreateSerializer(serializers.Serializer):
    tilt_strength = serializers.FloatField(
        required=False, default=1.0, min_value=0.0, max_value=2.0
    )
    extra_tickers = serializers.ListField(
        child=serializers.CharField(), required=False, default=list
    )
    drop_tickers = serializers.ListField(
        child=serializers.CharField(), required=False, default=list
    )
    as_of = serializers.DateField(required=False, allow_null=True, default=None)
    method = serializers.ChoiceField(
        choices=["bl_view_tilt", "bl_zscore_tilt"], required=False, default="bl_view_tilt"
    )


class ProposalSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    status = serializers.CharField()
    as_of = serializers.DateField()
    params = serializers.DictField()
    profile_version_id = serializers.UUIDField()
    profile_version_number = serializers.IntegerField(source="profile_version.version")
    universe = serializers.ListField(child=serializers.CharField())
    base_weights = serializers.DictField()
    target_weights = serializers.DictField()
    reasons = serializers.ListField()
    constraints = serializers.DictField()
    metrics = serializers.DictField()
    error = serializers.CharField()
    is_stale = serializers.BooleanField()
    is_active = serializers.BooleanField()
    applied_at = serializers.DateTimeField(allow_null=True)
    applied_summary = serializers.DictField()
    decisions = serializers.ListField()
    created_at = serializers.DateTimeField()
    finished_at = serializers.DateTimeField(allow_null=True)


def proposal_payload(proposal) -> dict:
    from apps.portfolios.services import ProposalService

    stale = ProposalService.is_stale(proposal)
    return {
        "id": proposal.id,
        "status": "applied" if proposal.applied_at else ("stale" if stale else proposal.status),
        "as_of": proposal.as_of,
        "params": proposal.params,
        "profile_version_id": proposal.profile_version_id,
        "profile_version": proposal.profile_version,
        "universe": proposal.universe,
        "base_weights": proposal.base_weights,
        "target_weights": proposal.target_weights,
        "reasons": proposal.reasons,
        "constraints": proposal.constraints,
        "metrics": proposal.metrics,
        "error": proposal.error,
        "is_stale": stale,
        "is_active": proposal.portfolio.active_proposal_id == proposal.id,
        "applied_at": proposal.applied_at,
        "applied_summary": proposal.applied_summary or {},
        "decisions": [
            {"action": d.action, "reason": d.reason, "created_at": d.created_at.isoformat()}
            for d in proposal.decisions.all()
        ],
        "created_at": proposal.created_at,
        "finished_at": proposal.finished_at,
    }


class ApplySerializer(serializers.Serializer):
    plan_hash = serializers.CharField(max_length=64)


class DecisionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["accept", "reject", "defer", "restore"])
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class NotificationSerializer(serializers.ModelSerializer):
    portfolio_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = Notification
        fields = ["id", "portfolio_id", "kind", "title", "text", "payload", "read_at", "created_at"]
        read_only_fields = fields
