from django.urls import path

from apps.portfolios import views

app_name = "portfolios"

urlpatterns = [
    path("", views.PortfolioListCreateView.as_view(), name="portfolio-list"),
    path("notifications/", views.NotificationListView.as_view(), name="notification-list"),
    path("<uuid:pk>/", views.PortfolioDetailView.as_view(), name="portfolio-detail"),
    path(
        "<uuid:pk>/valuation/", views.PortfolioValuationView.as_view(), name="portfolio-valuation"
    ),
    path("<uuid:pk>/history/", views.PortfolioHistoryView.as_view(), name="portfolio-history"),
    path("<uuid:pk>/report/", views.PortfolioReportView.as_view(), name="portfolio-report"),
    path(
        "<uuid:pk>/transactions/",
        views.TransactionListCreateView.as_view(),
        name="portfolio-transactions",
    ),
    path(
        "<uuid:pk>/transactions/summary/",
        views.TransactionSummaryView.as_view(),
        name="transaction-summary",
    ),
    path("<uuid:pk>/proposals/", views.ProposalListCreateView.as_view(), name="proposal-list"),
    path(
        "<uuid:pk>/proposals/<uuid:proposal_id>/",
        views.ProposalDetailView.as_view(),
        name="proposal-detail",
    ),
    path(
        "<uuid:pk>/proposals/<uuid:proposal_id>/apply/",
        views.ProposalApplyView.as_view(),
        name="proposal-apply",
    ),
    path(
        "<uuid:pk>/proposals/<uuid:proposal_id>/decide/",
        views.ProposalDecisionView.as_view(),
        name="proposal-decide",
    ),
]
