"""Views shared by the versioned AeroDK API."""

from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class ApiIndexView(APIView):
    """Public, minimal entry point for the current API version."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"name": "AeroDK AI API", "version": "v1"})
