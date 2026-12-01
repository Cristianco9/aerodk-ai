"""
URL configuration for config project.
"""
from django.contrib import admin
from django.db import connection
from django.http import JsonResponse
from django.urls import path


def health_check(request):
    """Report application health only when its configured database is reachable."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        return JsonResponse({"status": "unhealthy", "database": "unavailable"}, status=503)
    return JsonResponse({"status": "ok", "database": "ok"})


urlpatterns = [
    path("health/", health_check, name="health-check"),
    path("admin/", admin.site.urls),
]
