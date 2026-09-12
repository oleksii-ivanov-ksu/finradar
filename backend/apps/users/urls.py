from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.users import views

app_name = "users"

urlpatterns = [
    path("token/", TokenObtainPairView.as_view(), name="token-obtain"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("register/", views.RegisterView.as_view(), name="register"),
    path("demo/", views.DemoLoginView.as_view(), name="demo-login"),
    path("me/", views.MeView.as_view(), name="me"),
    path("profile/questionnaire/", views.QuestionnaireView.as_view(), name="questionnaire"),
    path("profile/draft/", views.ProfileDraftView.as_view(), name="profile-draft"),
    path("profile/compliance/", views.ProfileComplianceView.as_view(), name="profile-compliance"),
    path("profile/outcomes/", views.ProfileOutcomesView.as_view(), name="profile-outcomes"),
    path("profile/preview/", views.ProfilePreviewView.as_view(), name="profile-preview"),
    path("profile/versions/", views.ProfileVersionsView.as_view(), name="profile-versions"),
    path("profile/", views.ProfileView.as_view(), name="profile"),
]
