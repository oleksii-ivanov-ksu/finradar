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
    path("sectors/", views.SectorListView.as_view(), name="sector-list"),
    path("events/", views.EventListView.as_view(), name="event-list"),
]
