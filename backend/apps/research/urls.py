from django.urls import path

from apps.research import views

app_name = "research"

urlpatterns = [
    path("events/", views.EventBatchView.as_view(), name="events"),
]
