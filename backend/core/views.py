import logging

from django.core.cache import cache
from django.db import connection
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class HealthView(APIView):
    """Liveness/readiness probe: DB, Redis and S3 connectivity."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request: Request) -> Response:
        checks = {"db": self._check_db(), "redis": self._check_redis(), "s3": self._check_s3()}
        status = "ok" if all(checks.values()) else "degraded"
        return Response({"status": status, **checks})

    @staticmethod
    def _check_db() -> bool:
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            return True
        except Exception:  # noqa: BLE001 - probe must never raise
            logger.exception("health: database check failed")
            return False

    @staticmethod
    def _check_redis() -> bool:
        try:
            cache.set("health", "1", 5)
            return cache.get("health") == "1"
        except Exception:  # noqa: BLE001
            logger.exception("health: redis check failed")
            return False

    @staticmethod
    def _check_s3() -> bool:
        try:
            from django.core.files.storage import default_storage

            default_storage.exists("health.txt")
            return True
        except Exception:  # noqa: BLE001
            logger.exception("health: s3 check failed")
            return False
