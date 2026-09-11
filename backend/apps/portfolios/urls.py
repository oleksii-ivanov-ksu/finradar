from django.urls import path

from apps.portfolios import views

app_name = "portfolios"

urlpatterns = [
    path("", views.PortfolioListCreateView.as_view(), name="portfolio-list"),
    path("<uuid:pk>/", views.PortfolioDetailView.as_view(), name="portfolio-detail"),
    path(
        "<uuid:pk>/valuation/", views.PortfolioValuationView.as_view(), name="portfolio-valuation"
    ),
    path("<uuid:pk>/history/", views.PortfolioHistoryView.as_view(), name="portfolio-history"),
    path(
        "<uuid:pk>/transactions/",
        views.TransactionListCreateView.as_view(),
        name="portfolio-transactions",
    ),
]
