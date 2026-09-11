from django.contrib import admin

from apps.analysis.models import Evidence, InvestmentView, MethodRun


class EvidenceInline(admin.TabularInline):
    model = Evidence
    extra = 0
    readonly_fields = ["position", "quote", "grounded", "score", "method"]


@admin.register(InvestmentView)
class InvestmentViewAdmin(admin.ModelAdmin):
    list_display = [
        "instrument",
        "filing_type",
        "filing_date",
        "view_bps",
        "confidence",
        "architecture_id",
        "source",
        "model",
    ]
    list_filter = ["confidence", "architecture_id", "source", "filing_type"]
    search_fields = ["instrument__ticker"]
    list_select_related = ["instrument"]
    date_hierarchy = "view_date"
    inlines = [EvidenceInline]


@admin.register(MethodRun)
class MethodRunAdmin(admin.ModelAdmin):
    list_display = [
        "filing",
        "method_version",
        "model",
        "status",
        "input_tokens",
        "output_tokens",
        "started_at",
        "finished_at",
    ]
    list_filter = ["status", "method_version", "model"]
    readonly_fields = ["prompt_hash", "config", "error"]
    list_select_related = ["filing", "filing__instrument"]
