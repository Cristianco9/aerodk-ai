from rest_framework.permissions import SAFE_METHODS, BasePermission


class StaffWriteOrAuthenticatedReadOnly(BasePermission):
    """Allow any authenticated user to read; reserve catalog changes for staff."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return bool(request.user and request.user.is_authenticated)
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)
