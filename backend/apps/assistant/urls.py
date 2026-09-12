from django.urls import path

from apps.assistant import views

app_name = "assistant"

urlpatterns = [
    path("sessions/", views.SessionView.as_view(), name="session"),
    path("sessions/<uuid:session_id>/", views.SessionDetailView.as_view(), name="session-detail"),
    path("sessions/<uuid:session_id>/messages/", views.MessagesView.as_view(), name="messages"),
]
