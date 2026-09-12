from django.contrib.auth.password_validation import validate_password
from django.utils.translation import gettext as _
from rest_framework import serializers

from apps.users.models import InvestorProfileVersion, User


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    display_name = serializers.CharField(max_length=120, required=False, allow_blank=True)

    def validate_email(self, value: str) -> str:
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(_("A user with this email already exists."))
        return value

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value


class UserSerializer(serializers.ModelSerializer):
    initials = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "display_name",
            "initials",
            "is_demo",
            "research_consent",
            "date_joined",
        ]
        read_only_fields = ["id", "email", "is_demo", "date_joined", "initials"]


class ProfileSubmitSerializer(serializers.Serializer):
    answers = serializers.DictField()
    accepted_flags = serializers.ListField(
        child=serializers.CharField(max_length=40), required=False, default=list
    )


class ProfileDraftSerializer(serializers.Serializer):
    answers = serializers.DictField()
    block = serializers.CharField(max_length=16, required=False, allow_blank=True, default="")


class ProfileVersionSerializer(serializers.ModelSerializer):
    label = serializers.SerializerMethodField()
    explanation = serializers.SerializerMethodField()
    defaults = serializers.SerializerMethodField()
    changes = serializers.SerializerMethodField()
    proposals = serializers.SerializerMethodField()

    class Meta:
        model = InvestorProfileVersion
        fields = [
            "id",
            "version",
            "questionnaire_version",
            "answers",
            "score",
            "knowledge_score",
            "capacity_score",
            "tolerance_score",
            "band",
            "risk_tolerance",
            "label",
            "goal",
            "horizon_years",
            "drawdown_reaction",
            "excluded_sectors",
            "excluded_industries",
            "excluded_tickers",
            "max_position_weight",
            "max_sector_weight",
            "min_cash_weight",
            "sigma_scale",
            "covariance_window_months",
            "rebalance_frequency",
            "default_tilt",
            "loss_aversion",
            "behaviour",
            "budget_amount",
            "contribution_monthly",
            "target_amount",
            "target_date",
            "required_return_pct",
            "need_fit",
            "range_floor_pct",
            "range_ceiling_pct",
            "overrides",
            "consistency_flags",
            "derived_from",
            "defaults",
            "explanation",
            "changes",
            "proposals",
            "created_at",
        ]
        read_only_fields = fields

    def get_label(self, obj) -> str:
        from apps.users.services import ProfileService

        return ProfileService.parameters(obj).label

    def get_explanation(self, obj) -> list[dict]:
        from apps.users.services import ProfileMapper, ProfileService

        return ProfileMapper.explain(ProfileService.parameters(obj))

    def get_defaults(self, obj) -> dict:
        from apps.users.services import ProfileService

        return ProfileService.parameters(obj).defaults

    def get_changes(self, obj) -> list[dict]:
        previous = self.context.get("previous", {}).get(obj.id)
        if previous is None:
            return []
        from apps.users.services import ProfileService

        return ProfileService.diff(previous, obj)

    def get_proposals(self, obj) -> dict:
        counts = self.context.get("proposal_counts")
        if counts is None:
            return {"total": 0, "stale": 0}
        return counts.get(obj.id, {"total": 0, "stale": 0})
