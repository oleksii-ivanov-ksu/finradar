"""Consistent ``{"error": ...}`` shape for every non-2xx API response."""

from rest_framework.response import Response
from rest_framework.views import exception_handler


def api_exception_handler(exc: Exception, context: dict) -> Response | None:
    response = exception_handler(exc, context)
    if response is None:
        return None
    data = response.data
    if isinstance(data, dict) and "detail" in data and len(data) == 1:
        response.data = {"error": data["detail"]}
        code = getattr(data["detail"], "code", None)
        if code and code not in ("permission_denied", "not_authenticated", "error"):
            response.data["code"] = code
    elif not isinstance(data, dict) or "error" not in data:
        response.data = {"error": "validation_error", "fields": data}
    return response
