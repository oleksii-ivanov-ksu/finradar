from django.urls import path

from apps.market import views

app_name = "market"

urlpatterns = [
    path("instruments/", views.InstrumentListView.as_view(), name="instrument-list"),
    path(
        "instruments/<str:ticker>/", views.InstrumentDetailView.as_view(), name="instrument-detail"
    ),
    path(
        "instruments/<str:ticker>/prices/",
        views.InstrumentPricesView.as_view(),
        name="instrument-prices",
    ),
    path(
        "instruments/<str:ticker>/filings/",
        views.InstrumentFilingsView.as_view(),
        name="instrument-filings",
    ),
    path(
        "instruments/<str:ticker>/fundamentals/",
        views.InstrumentFundamentalsView.as_view(),
        name="instrument-fundamentals",
    ),
    path(
        "instruments/<str:ticker>/estimates/",
        views.InstrumentEstimatesView.as_view(),
        name="instrument-estimates",
    ),
    path(
        "instruments/<str:ticker>/consensus/",
        views.InstrumentConsensusView.as_view(),
        name="instrument-consensus",
    ),
    path(
        "instruments/<str:ticker>/metrics/",
        views.InstrumentMetricsView.as_view(),
        name="instrument-metrics",
    ),
    path(
        "instruments/<str:ticker>/segments/",
        views.InstrumentSegmentsView.as_view(),
        name="instrument-segments",
    ),
    path(
        "instruments/<str:ticker>/insiders/",
        views.InstrumentInsidersView.as_view(),
        name="instrument-insiders",
    ),
    path(
        "instruments/<str:ticker>/news/",
        views.InstrumentNewsView.as_view(),
        name="instrument-news",
    ),
    path(
        "filings/<uuid:filing_id>/passages/",
        views.FilingPassagesView.as_view(),
        name="filing-passages",
    ),
    path("news/", views.NewsFeedView.as_view(), name="news-feed"),
    path("markets/overview/", views.MarketsOverviewView.as_view(), name="markets-overview"),
    path("markets/tape/", views.TapeView.as_view(), name="markets-tape"),
    path("sectors/", views.SectorListView.as_view(), name="sector-list"),
    path("exchanges/status/", views.ExchangeStatusView.as_view(), name="exchange-status"),
    path("rates/treasury/", views.TreasuryRatesView.as_view(), name="treasury-rates"),
    path("sectors/snapshot/", views.SectorSnapshotView.as_view(), name="sector-snapshot"),
    path("macro/indicators/", views.EconomicIndicatorView.as_view(), name="macro-indicators"),
    path("events/", views.EventListView.as_view(), name="event-list"),
]
