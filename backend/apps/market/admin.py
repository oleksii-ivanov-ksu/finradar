from django.contrib import admin

from apps.market.models import (
    AnalystEstimate,
    CorporateEvent,
    Filing,
    FundamentalRecord,
    Instrument,
    PriceBar,
    UniverseVersion,
)


@admin.register(Instrument)
class InstrumentAdmin(admin.ModelAdmin):
    list_display = ["ticker", "name", "sector", "fmp_coverage", "is_active", "profile_synced_at"]
    list_filter = ["sector", "fmp_coverage", "is_active"]
    search_fields = ["ticker", "name", "cik"]


@admin.register(UniverseVersion)
class UniverseVersionAdmin(admin.ModelAdmin):
    list_display = ["name", "version", "is_default", "created_at"]
    filter_horizontal = ["instruments"]


@admin.register(PriceBar)
class PriceBarAdmin(admin.ModelAdmin):
    list_display = ["instrument", "date", "close", "volume", "source"]
    list_filter = ["source"]
    search_fields = ["instrument__ticker"]
    date_hierarchy = "date"
    list_select_related = ["instrument"]


@admin.register(FundamentalRecord)
class FundamentalRecordAdmin(admin.ModelAdmin):
    list_display = [
        "instrument",
        "statement",
        "fiscal_year",
        "fiscal_period",
        "period_end",
        "quality_status",
        "source",
    ]
    list_filter = ["statement", "period_type", "quality_status", "source"]
    search_fields = ["instrument__ticker"]
    list_select_related = ["instrument"]


@admin.register(Filing)
class FilingAdmin(admin.ModelAdmin):
    list_display = ["instrument", "form", "filing_date", "status", "source", "content_length"]
    list_filter = ["form", "status", "source"]
    search_fields = ["instrument__ticker", "accession"]
    date_hierarchy = "filing_date"
    list_select_related = ["instrument"]
    readonly_fields = ["content_hash", "storage_key", "sections_found"]


@admin.register(AnalystEstimate)
class AnalystEstimateAdmin(admin.ModelAdmin):
    list_display = [
        "instrument",
        "period_end",
        "eps_avg",
        "eps_low",
        "eps_high",
        "num_analysts_eps",
        "source",
    ]
    search_fields = ["instrument__ticker"]
    list_select_related = ["instrument"]


@admin.register(CorporateEvent)
class CorporateEventAdmin(admin.ModelAdmin):
    list_display = ["date", "kind", "instrument", "title", "country", "impact"]
    list_filter = ["kind", "impact", "country"]
    search_fields = ["title", "instrument__ticker"]
    date_hierarchy = "date"
