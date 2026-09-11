from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from core.views import HealthView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", HealthView.as_view(), name="health"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    path("api/auth/", include("apps.users.urls")),
    path("api/market/", include("apps.market.urls")),
    path("api/analysis/", include("apps.analysis.urls")),
    path("api/portfolios/", include("apps.portfolios.urls")),
    path("api/assistant/", include("apps.assistant.urls")),
    path("api/research/", include("apps.research.urls")),
]
