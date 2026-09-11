from django.contrib import admin

from apps.portfolios.models import (
    Decision,
    Notification,
    Portfolio,
    Position,
    ProposalVersion,
    Transaction,
)


class PositionInline(admin.TabularInline):
    model = Position
    extra = 0
    readonly_fields = ["instrument", "quantity", "avg_cost"]


@admin.register(Portfolio)
class PortfolioAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "kind", "cash", "profile_version", "created_at"]
    list_filter = ["kind"]
    search_fields = ["name", "owner__email"]
    inlines = [PositionInline]


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = [
        "portfolio",
        "kind",
        "instrument",
        "quantity",
        "price",
        "amount",
        "cash_after",
        "executed_at",
    ]
    list_filter = ["kind"]
    search_fields = ["portfolio__name", "instrument__ticker"]
    list_select_related = ["portfolio", "instrument"]


@admin.register(ProposalVersion)
class ProposalVersionAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "portfolio",
        "status",
        "as_of",
        "profile_version",
        "created_at",
        "finished_at",
    ]
    list_filter = ["status"]
    readonly_fields = [
        "universe",
        "base_weights",
        "target_weights",
        "reasons",
        "constraints",
        "metrics",
        "error",
    ]


@admin.register(Decision)
class DecisionAdmin(admin.ModelAdmin):
    list_display = ["proposal", "user", "action", "created_at"]
    list_filter = ["action"]


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["created_at", "user", "kind", "title", "read_at"]
    list_filter = ["kind"]
