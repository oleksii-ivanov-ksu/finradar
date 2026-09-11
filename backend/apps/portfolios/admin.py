from django.contrib import admin

from apps.portfolios.models import Portfolio, Position, Transaction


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
