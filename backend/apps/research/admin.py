from django.contrib import admin

from apps.research.models import InteractionEvent


@admin.register(InteractionEvent)
class InteractionEventAdmin(admin.ModelAdmin):
    list_display = [
        "created_at",
        "research_id",
        "action",
        "experiment",
        "condition_id",
        "scenario_id",
    ]
    list_filter = ["action", "experiment", "condition_id"]
    search_fields = ["research_id", "action"]
    readonly_fields = ["payload"]
