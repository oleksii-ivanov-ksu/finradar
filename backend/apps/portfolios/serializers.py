from rest_framework import serializers

from apps.market.models import Instrument
from apps.portfolios.models import Portfolio, Transaction


class PortfolioSerializer(serializers.ModelSerializer):
    profile_version_id = serializers.UUIDField(read_only=True)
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
                raise serializers.ValidationError({"ticker": "Невідомий тікер."})
            attrs["instrument"] = instrument
        return attrs
