from django.urls import path

from apps.assistant import views

app_name = "assistant"

urlpatterns = [
    path("quota/", views.QuotaView.as_view(), name="quota"),
    path("sessions/", views.SessionView.as_view(), name="session"),
    path("sessions/<uuid:session_id>/", views.SessionDetailView.as_view(), name="session-detail"),
    path("sessions/<uuid:session_id>/messages/", views.MessagesView.as_view(), name="messages"),
    path("sessions/<uuid:session_id>/actions/", views.ActionListView.as_view(), name="actions"),
    path(
        "sessions/<uuid:session_id>/actions/<uuid:action_id>/",
        views.ActionDetailView.as_view(),
        name="action-detail",
    ),
    path(
        "sessions/<uuid:session_id>/actions/<uuid:action_id>/confirm/",
        views.ActionConfirmView.as_view(),
        name="action-confirm",
    ),
    path(
        "sessions/<uuid:session_id>/actions/<uuid:action_id>/cancel/",
        views.ActionCancelView.as_view(),
        name="action-cancel",
    ),
]
