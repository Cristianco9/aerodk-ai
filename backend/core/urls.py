from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.users.views import (
    LogoutView,
    ProfileView,
    RegistrationView,
    TokenRefreshView,
    TokenView,
)
from .views import ApiIndexView

from apps.satellites.views import SatelliteViewSet
from apps.orbital_data.views import TLEObservationViewSet
from apps.space_weather.views import DailySpaceWeatherViewSet
from apps.datasets.views import DatasetViewSet
from apps.predictions.views import ModelVersionViewSet, PredictionViewSet
from apps.training.views import TrainingJobViewSet

router = SimpleRouter()
router.register("satellites", SatelliteViewSet, basename="satellite")
router.register("orbital-data", TLEObservationViewSet, basename="orbital-data")
router.register("space-weather", DailySpaceWeatherViewSet, basename="space-weather")
router.register("datasets", DatasetViewSet, basename="dataset")
router.register("models", ModelVersionViewSet, basename="model-version")
router.register("predictions", PredictionViewSet, basename="prediction")
router.register("training-jobs", TrainingJobViewSet, basename="training-job")

urlpatterns = [
    path("", ApiIndexView.as_view(), name="api-v1-index"),
    path("auth/register/", RegistrationView.as_view(), name="auth-register"),
    path("auth/token/", TokenView.as_view(), name="auth-token"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="auth-token-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/profile/", ProfileView.as_view(), name="auth-profile"),
    *router.urls,
]
