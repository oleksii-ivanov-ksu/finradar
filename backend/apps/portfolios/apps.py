from django.apps import AppConfig


class PortfoliosConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.portfolios"

    def ready(self) -> None:
        from apps.portfolios import tasks  # noqa: F401 - connects the view_generated receiver
