from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from apps.users.models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ["email"]
    list_display = ["email", "display_name", "is_demo", "is_staff", "is_active"]
    list_filter = ["is_demo", "is_staff", "is_active"]
    search_fields = ["email", "display_name"]
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile", {"fields": ("display_name", "is_demo", "research_consent")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups")}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("email", "password1", "password2")}),)


from apps.users.models import InvestorProfileVersion  # noqa: E402


@admin.register(InvestorProfileVersion)
class InvestorProfileVersionAdmin(admin.ModelAdmin):
    list_display = [
        "user",
        "version",
        "band",
        "risk_tolerance",
        "score",
        "horizon_years",
        "max_position_weight",
        "created_at",
    ]
    list_filter = ["band", "risk_tolerance", "questionnaire_version"]
    search_fields = ["user__email"]
