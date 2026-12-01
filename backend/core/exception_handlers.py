"""Shared JSON error formatting for Django REST Framework endpoints."""

from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    """Wrap DRF errors in a stable envelope while retaining standard status codes."""
    response = exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    if isinstance(data, dict) and "detail" in data:
        message = str(data["detail"])
        details = None
    else:
        message = "The request could not be processed."
        details = data

    code = data.get("code") if isinstance(data, dict) else None
    if code is None:
        code = getattr(exc, "default_code", "error")

    response.data = {
        "error": {
            "code": str(code),
            "message": message,
            "details": details,
        }
    }
    return response
