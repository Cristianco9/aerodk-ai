from django.urls import path

from apps.users.views import (
    LogoutView,
    ProfileView,
    RegistrationView,
    TokenRefreshView,
    TokenView,
)
from .views import ApiIndexView

urlpatterns = [
    path("", ApiIndexView.as_view(), name="api-v1-index"),
    path("auth/register/", RegistrationView.as_view(), name="auth-register"),
    path("auth/token/", TokenView.as_view(), name="auth-token"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="auth-token-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/profile/", ProfileView.as_view(), name="auth-profile"),
]
