from django.urls import path

from apps.analysis import views

app_name = "analysis"

urlpatterns = [
    path("signals/", views.SignalListView.as_view(), name="signal-list"),
    path(
        "instruments/<str:ticker>/views/",
        views.InstrumentViewsView.as_view(),
        name="instrument-views",
    ),
    path(
        "instruments/<str:ticker>/generate/",
        views.GenerateViewView.as_view(),
        name="instrument-generate",
    ),
    path("views/<uuid:pk>/", views.ViewDetailView.as_view(), name="view-detail"),
    path("filings/<uuid:filing_id>/runs/", views.FilingRunsView.as_view(), name="filing-runs"),
]
